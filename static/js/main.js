// ============================================================
// CINEMATCH - Client-side Logic
// ============================================================

document.addEventListener('DOMContentLoaded', () => {
    // State
    let selectedMovie = null;
    let selectedMethod = 'hybrid';
    let searchTimeout = null;

    // Elements
    const heroSearch = document.getElementById('hero-search');
    const heroDropdown = document.getElementById('search-results');
    const movieInput = document.getElementById('movie-input');
    const movieDropdown = document.getElementById('movie-dropdown');
    const sourceMovie = document.getElementById('source-movie');
    const recommendBtn = document.getElementById('recommend-btn');
    const resultsContainer = document.getElementById('recommendations');
    const resultsTitle = document.getElementById('results-title');
    const resultsCount = document.getElementById('results-count');
    const methodBtns = document.querySelectorAll('.method-btn');
    const trendingUseBtns = document.querySelectorAll('.trending-use-btn');
    const trendingCards = document.querySelectorAll('.trending-card');

    // ============================================================
    // SEARCH FUNCTIONALITY
    // ============================================================

    function debounce(fn, delay) {
        let timer;
        return (...args) => {
            clearTimeout(timer);
            timer = setTimeout(() => fn(...args), delay);
        };
    }

    async function searchMovies(query, dropdown) {
        if (query.length < 2) {
            dropdown.classList.remove('active');
            return;
        }

        try {
            const res = await fetch(`/api/search?q=${encodeURIComponent(query)}`);
            const data = await res.json();

            if (data.length === 0) {
                dropdown.innerHTML = '<div class="search-item"><span class="search-item-title" style="color: var(--text-muted)">No movies found</span></div>';
                dropdown.classList.add('active');
                return;
            }

            dropdown.innerHTML = data.map(m => `
                <div class="search-item" data-title="${escapeHtml(m.title)}" data-genres="${m.genres.join(', ')}" data-rating="${m.rating}" data-year="${m.year}">
                    <div class="search-item-title">${highlightMatch(m.title, query)}</div>
                    <div class="search-item-meta">${m.genres.slice(0, 3).join(' · ')} · ★ ${m.rating} · ${m.year}</div>
                </div>
            `).join('');

            dropdown.classList.add('active');
        } catch (err) {
            console.error('Search error:', err);
        }
    }

    function highlightMatch(text, query) {
        const regex = new RegExp(`(${escapeRegex(query)})`, 'gi');
        return text.replace(regex, '<strong style="color: var(--accent-light)">$1</strong>');
    }

    function escapeRegex(str) {
        return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }

    function escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }

    // Hero search
    heroSearch.addEventListener('input', debounce((e) => {
        searchMovies(e.target.value, heroDropdown);
    }, 250));

    heroDropdown.addEventListener('click', (e) => {
        const item = e.target.closest('.search-item');
        if (!item) return;

        const title = item.dataset.title;
        movieInput.value = title;
        selectMovie(title, item.dataset.genres, item.dataset.rating, item.dataset.year);
        heroSearch.value = '';
        heroDropdown.classList.remove('active');

        // Scroll to discover
        document.getElementById('discover').scrollIntoView({ behavior: 'smooth' });
    });

    // Movie input search
    movieInput.addEventListener('input', debounce((e) => {
        searchMovies(e.target.value, movieDropdown);
    }, 250));

    movieDropdown.addEventListener('click', (e) => {
        const item = e.target.closest('.search-item');
        if (!item) return;

        const title = item.dataset.title;
        movieInput.value = title;
        selectMovie(title, item.dataset.genres, item.dataset.rating, item.dataset.year);
        movieDropdown.classList.remove('active');
    });

    // Close dropdowns on outside click
    document.addEventListener('click', (e) => {
        if (!heroSearch.contains(e.target) && !heroDropdown.contains(e.target)) {
            heroDropdown.classList.remove('active');
        }
        if (!movieInput.contains(e.target) && !movieDropdown.contains(e.target)) {
            movieDropdown.classList.remove('active');
        }
    });

    // ============================================================
    // MOVIE SELECTION
    // ============================================================

    function selectMovie(title, genres, rating, year) {
        selectedMovie = title;

        sourceMovie.classList.remove('hidden');
        sourceMovie.querySelector('.source-movie-title').textContent = title;
        sourceMovie.querySelector('.source-movie-genres').textContent = genres;
        sourceMovie.querySelector('.source-movie-rating').textContent = `★ ${rating} · ${year}`;

        recommendBtn.disabled = false;
    }

    // ============================================================
    // METHOD SELECTION
    // ============================================================

    methodBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            methodBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            selectedMethod = btn.dataset.method;
        });
    });

    // ============================================================
    // RECOMMENDATIONS
    // ============================================================

    recommendBtn.addEventListener('click', async () => {
        if (!selectedMovie) return;

        // Show loading
        const btnText = recommendBtn.querySelector('.btn-text');
        const btnLoader = recommendBtn.querySelector('.btn-loader');
        btnText.textContent = 'Finding movies...';
        btnLoader.classList.remove('hidden');
        recommendBtn.disabled = true;

        try {
            const res = await fetch('/api/recommend', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    title: selectedMovie,
                    method: selectedMethod,
                    n: 12
                })
            });

            const data = await res.json();

            if (data.error) {
                resultsContainer.innerHTML = `
                    <div class="empty-state">
                        <div class="empty-icon">&#9888;</div>
                        <p>${data.error}</p>
                    </div>
                `;
                return;
            }

            resultsTitle.textContent = `Recommendations for "${data.source.title}"`;
            resultsCount.textContent = `${data.count} movies`;

            resultsContainer.innerHTML = data.recommendations.map((rec, i) => `
                <div class="rec-card" style="animation-delay: ${i * 0.05}s">
                    <div class="rec-rank">${i + 1}</div>
                    <div class="rec-info">
                        <div class="rec-title">${escapeHtml(rec.title)}</div>
                        <div class="rec-genres">
                            ${rec.genres.slice(0, 4).map(g => `<span class="genre-tag">${g}</span>`).join('')}
                        </div>
                        <div class="rec-meta">
                            <span><span class="star">&#9733;</span> ${rec.rating}</span>
                            <span>${rec.num_ratings} ratings</span>
                            <span>${rec.year}</span>
                        </div>
                    </div>
                    <div class="rec-score">${rec.similarity.toFixed(2)}</div>
                </div>
            `).join('');

        } catch (err) {
            console.error('Recommendation error:', err);
            resultsContainer.innerHTML = `
                <div class="empty-state">
                    <div class="empty-icon">&#9888;</div>
                    <p>Something went wrong. Please try again.</p>
                </div>
            `;
        } finally {
            btnText.textContent = 'Get Recommendations';
            btnLoader.classList.add('hidden');
            recommendBtn.disabled = false;
        }
    });

    // ============================================================
    // TRENDING MOVIES
    // ============================================================

    trendingUseBtns.forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const card = btn.closest('.trending-card');
            const title = card.dataset.title;
            movieInput.value = title;

            // Fetch movie details for display
            fetch(`/api/search?q=${encodeURIComponent(title)}`)
                .then(res => res.json())
                .then(data => {
                    if (data.length > 0) {
                        const movie = data.find(m => m.title === title) || data[0];
                        selectMovie(title, movie.genres.join(', '), movie.rating, movie.year);
                    }
                });

            document.getElementById('discover').scrollIntoView({ behavior: 'smooth' });
        });
    });

    trendingCards.forEach(card => {
        card.addEventListener('click', () => {
            const title = card.dataset.title;
            movieInput.value = title;

            fetch(`/api/search?q=${encodeURIComponent(title)}`)
                .then(res => res.json())
                .then(data => {
                    if (data.length > 0) {
                        const movie = data.find(m => m.title === title) || data[0];
                        selectMovie(title, movie.genres.join(', '), movie.rating, movie.year);
                    }
                });

            document.getElementById('discover').scrollIntoView({ behavior: 'smooth' });
        });
    });

    // ============================================================
    // SMOOTH SCROLL
    // ============================================================

    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function(e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({ behavior: 'smooth' });
            }
        });
    });

    // ============================================================
    // INTERSECTION OBSERVER (Scroll animations)
    // ============================================================

    const observerOptions = {
        threshold: 0.1,
        rootMargin: '0px 0px -50px 0px'
    };

    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }
        });
    }, observerOptions);

    document.querySelectorAll('.card, .trending-card, .section-header').forEach(el => {
        el.style.opacity = '0';
        el.style.transform = 'translateY(20px)';
        el.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
        observer.observe(el);
    });
});
