# CineMatch - AI Movie Recommender

A beautiful, lightweight movie recommendation system using content-based + collaborative filtering on the MovieLens 100K dataset.

## Tech Stack

- **Backend**: Flask (Python)
- **Frontend**: Vanilla HTML/CSS/JS (no frameworks)
- **ML**: Pandas + NumPy + Scikit-learn + SciPy
- **Design**: Glassmorphism dark theme

## Quick Start

```bash
pip install flask pandas numpy scikit-learn scipy
python app.py
```

Open http://localhost:5000

## Features

- **Hybrid Recommendations**: Combines content-based and collaborative filtering
- **3 Methods**: Hybrid, Content-based, User-based collaborative filtering
- **Real-time Search**: Instant movie search with autocomplete
- **Trending**: Top-rated movies from the community
- **Beautiful UI**: Dark glassmorphism design with smooth animations

## Project Structure

```
movie-recommender/
├── app.py              # Flask backend + ML engine
├── requirements.txt    # Dependencies (~5 packages)
├── data/               # MovieLens 100K dataset
├── templates/
│   └── index.html      # Main page
└── static/
    ├── css/
    │   └── style.css   # Custom styling
    └── js/
        └── main.js     # Client-side logic
```

## How It Works

### Content-Based Filtering
- TF-IDF vectorization on movie genres
- Cosine similarity between movies
- Recommends movies with similar genre profiles

### Collaborative Filtering
- User-item interaction matrix
- SVD decomposition (50 latent factors)
- Predicts ratings based on user behavior

### Hybrid Approach
- Blends content similarity (50%) with collaborative scores (50%)
- Normalized scoring for fair comparison
- Best of both worlds
