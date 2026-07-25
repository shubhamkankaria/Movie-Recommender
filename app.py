import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from scipy.sparse.linalg import svds
from scipy.sparse import csr_matrix
from flask import Flask, render_template, jsonify, request
import os

app = Flask(__name__)

# ============================================================
# RECOMMENDATION ENGINE
# ============================================================

DATA_PATH = os.path.join(os.path.dirname(__file__), 'data', 'ml-100k')

# Load data
print("Loading MovieLens dataset...")
movies_cols = ['movie_id', 'title', 'release_date', 'video_release_date', 'imdb_url',
               'unknown', 'Action', 'Adventure', 'Animation', 'Children', 'Comedy',
               'Crime', 'Documentary', 'Drama', 'Fantasy', 'Film-Noir', 'Horror',
               'Musical', 'Mystery', 'Romance', 'Sci-Fi', 'Thriller', 'War', 'Western']
movies = pd.read_csv(os.path.join(DATA_PATH, 'u.item'), sep='|',
                     names=movies_cols, encoding='latin-1')

ratings_cols = ['user_id', 'movie_id', 'rating', 'timestamp']
ratings = pd.read_csv(os.path.join(DATA_PATH, 'u.data'), sep='\t', names=ratings_cols)

# Clean movies
movies = movies[['movie_id', 'title', 'release_date'] + [c for c in movies_cols if c not in ['movie_id','title','release_date','video_release_date','imdb_url']]]
movies['title'] = movies['title'].str.strip()

# Genre columns
genre_cols = ['unknown', 'Action', 'Adventure', 'Animation', 'Children', 'Comedy',
              'Crime', 'Documentary', 'Drama', 'Fantasy', 'Film-Noir', 'Horror',
              'Musical', 'Mystery', 'Romance', 'Sci-Fi', 'Thriller', 'War', 'Western']

def get_genres(row):
    return ' '.join([g for g in genre_cols if row.get(g) == 1])

movies['genres'] = movies.apply(get_genres, axis=1)
movies['genre_list'] = movies['genres'].apply(lambda x: x.split())

print(f"Loaded {len(movies)} movies, {len(ratings)} ratings")

# ============================================================
# CONTENT-BASED FILTERING
# ============================================================
print("Building content-based model...")
tfidf = TfidfVectorizer(stop_words='english')
tfidf_matrix = tfidf.fit_transform(movies['genres'])
cosine_sim = cosine_similarity(tfidf_matrix, tfidf_matrix)
indices = pd.Series(movies.index, index=movies['title'].str.lower())

# ============================================================
# COLLABORATIVE FILTERING
# ============================================================
print("Building collaborative filtering model...")
user_item = ratings.pivot_table(index='user_id', columns='movie_id', values='rating').fillna(0)
sparse_mat = csr_matrix(user_item.values)
U, sigma, Vt = svds(sparse_mat, k=50)
sigma_diag = np.diag(sigma)
predicted_ratings = np.dot(np.dot(U, sigma_diag), Vt)
predicted_df = pd.DataFrame(predicted_ratings, index=user_item.index, columns=user_item.columns)

# Precompute
avg_ratings = ratings.groupby('movie_id').agg({'rating': ['mean', 'count']})
avg_ratings.columns = ['avg_rating', 'num_ratings']
avg_ratings_dict = avg_ratings['avg_rating'].to_dict()
num_ratings_dict = avg_ratings['num_ratings'].to_dict()

print("Models ready!")

# ============================================================
# API ROUTES
# ============================================================

@app.route('/')
def index():
    # Get stats
    stats = {
        'total_movies': len(movies),
        'total_users': ratings['user_id'].nunique(),
        'total_ratings': len(ratings),
        'total_genres': len(genre_cols)
    }

    # Get trending movies (top rated with 50+ ratings)
    popular = avg_ratings[avg_ratings['num_ratings'] >= 50].sort_values('avg_rating', ascending=False).head(12)
    trending = []
    for mid in popular.index:
        m = movies[movies['movie_id'] == mid]
        if not m.empty:
            trending.append({
                'title': m.iloc[0]['title'],
                'genres': m.iloc[0]['genre_list'],
                'rating': round(avg_ratings_dict.get(mid, 0), 2),
                'num_ratings': int(num_ratings_dict.get(mid, 0)),
                'year': str(m.iloc[0]['release_date'])[-4:] if pd.notna(m.iloc[0]['release_date']) else 'N/A'
            })

    return render_template('index.html', stats=stats, trending=trending)

@app.route('/api/search')
def api_search():
    query = request.args.get('q', '').lower().strip()
    if not query or len(query) < 2:
        return jsonify([])

    matches = movies[movies['title'].str.lower().str.contains(query, na=False)].head(8)
    results = []
    for _, row in matches.iterrows():
        mid = row['movie_id']
        results.append({
            'title': row['title'],
            'genres': row['genre_list'],
            'rating': round(avg_ratings_dict.get(mid, 0), 2),
            'num_ratings': int(num_ratings_dict.get(mid, 0)),
            'year': str(row['release_date'])[-4:] if pd.notna(row['release_date']) else 'N/A'
        })
    return jsonify(results)

@app.route('/api/recommend', methods=['POST'])
def api_recommend():
    data = request.get_json()
    title = data.get('title', '').strip()
    method = data.get('method', 'hybrid')
    n = int(data.get('n', 10))

    if not title:
        return jsonify({'error': 'No movie title provided'}), 400

    title_lower = title.lower()
    if title_lower not in indices:
        return jsonify({'error': f'Movie "{title}" not found'}), 404

    recs = []

    if method == 'content':
        idx = indices[title_lower]
        sim_scores = list(enumerate(cosine_sim[idx]))
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)[1:n+1]
        movie_indices = [i[0] for i in sim_scores]
        scores = [round(i[1], 3) for i in sim_scores]

        for i, midx in enumerate(movie_indices):
            row = movies.iloc[midx]
            mid = row['movie_id']
            recs.append({
                'title': row['title'],
                'genres': row['genre_list'],
                'rating': round(avg_ratings_dict.get(mid, 0), 2),
                'num_ratings': int(num_ratings_dict.get(mid, 0)),
                'similarity': scores[i],
                'year': str(row['release_date'])[-4:] if pd.notna(row['release_date']) else 'N/A',
                'method': 'content'
            })

    elif method == 'collaborative':
        # Pick a random active user
        user_ratings_count = ratings.groupby('user_id').size()
        active_users = user_ratings_count[user_ratings_count >= 50].index
        user_id = np.random.choice(active_users)

        if user_id not in predicted_df.index:
            return jsonify({'error': 'User not found'}), 404

        user_pred = predicted_df.loc[user_id].sort_values(ascending=False)
        already_rated = ratings[ratings['user_id'] == user_id]['movie_id'].tolist()
        user_pred = user_pred[~user_pred.index.isin(already_rated)]
        top_ids = user_pred.head(n).index.tolist()

        for mid in top_ids:
            row = movies[movies['movie_id'] == mid]
            if not row.empty:
                row = row.iloc[0]
                recs.append({
                    'title': row['title'],
                    'genres': row['genre_list'],
                    'rating': round(avg_ratings_dict.get(mid, 0), 2),
                    'num_ratings': int(num_ratings_dict.get(mid, 0)),
                    'similarity': round(user_pred.get(mid, 0), 3),
                    'year': str(row['release_date'])[-4:] if pd.notna(row['release_date']) else 'N/A',
                    'method': 'collaborative'
                })

    else:  # hybrid
        # Content-based
        idx = indices[title_lower]
        sim_scores = list(enumerate(cosine_sim[idx]))
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)[1:n+1]

        # Collaborative
        user_ratings_count = ratings.groupby('user_id').size()
        active_users = user_ratings_count[user_ratings_count >= 50].index
        user_id = np.random.choice(active_users)

        user_pred = predicted_df.loc[user_id].sort_values(ascending=False)
        already_rated = ratings[ratings['user_id'] == user_id]['movie_id'].tolist()
        user_pred = user_pred[~user_pred.index.isin(already_rated)]

        # Combine scores
        combined = {}
        for i, (midx, score) in enumerate(sim_scores):
            mid = movies.iloc[midx]['movie_id']
            combined[mid] = {'content_score': score, 'collab_score': user_pred.get(mid, 0)}

        for mid in user_pred.head(n*2).index:
            if mid not in combined:
                content_idx = movies[movies['movie_id'] == mid].index
                if len(content_idx) > 0:
                    cs = cosine_sim[idx][content_idx[0]]
                    combined[mid] = {'content_score': cs, 'collab_score': user_pred[mid]}

        # Normalize and blend
        if combined:
            max_content = max(v['content_score'] for v in combined.values()) or 1
            max_collab = max(v['collab_score'] for v in combined.values()) or 1

            for mid in combined:
                combined[mid]['final'] = (0.5 * combined[mid]['content_score'] / max_content +
                                         0.5 * combined[mid]['collab_score'] / max_collab)

            sorted_mids = sorted(combined.keys(), key=lambda x: combined[x]['final'], reverse=True)[:n]

            for mid in sorted_mids:
                row = movies[movies['movie_id'] == mid]
                if not row.empty:
                    row = row.iloc[0]
                    recs.append({
                        'title': row['title'],
                        'genres': row['genre_list'],
                        'rating': round(avg_ratings_dict.get(mid, 0), 2),
                        'num_ratings': int(num_ratings_dict.get(mid, 0)),
                        'similarity': round(combined[mid]['final'], 3),
                        'year': str(row['release_date'])[-4:] if pd.notna(row['release_date']) else 'N/A',
                        'method': 'hybrid'
                    })

    # Get source movie info
    source = movies[movies['title'].str.lower() == title_lower].iloc[0]
    source_info = {
        'title': source['title'],
        'genres': source['genre_list'],
        'rating': round(avg_ratings_dict.get(source['movie_id'], 0), 2),
        'num_ratings': int(num_ratings_dict.get(source['movie_id'], 0)),
        'year': str(source['release_date'])[-4:] if pd.notna(source['release_date']) else 'N/A'
    }

    return jsonify({
        'source': source_info,
        'recommendations': recs,
        'method': method,
        'count': len(recs)
    })

@app.route('/api/trending')
def api_trending():
    popular = avg_ratings[avg_ratings['num_ratings'] >= 30].sort_values('avg_rating', ascending=False).head(20)
    trending = []
    for mid in popular.index:
        m = movies[movies['movie_id'] == mid]
        if not m.empty:
            m = m.iloc[0]
            trending.append({
                'title': m['title'],
                'genres': m['genre_list'],
                'rating': round(avg_ratings_dict.get(mid, 0), 2),
                'num_ratings': int(num_ratings_dict.get(mid, 0)),
                'year': str(m['release_date'])[-4:] if pd.notna(m['release_date']) else 'N/A'
            })
    return jsonify(trending)

@app.route('/api/genres')
def api_genres():
    genre_stats = {}
    for g in genre_cols:
        count = (movies[g] == 1).sum()
        genre_stats[g] = count
    return jsonify(genre_stats)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
