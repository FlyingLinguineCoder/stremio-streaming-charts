# US Streaming Charts for Stremio

This standalone catalog add-on reads the two public premiere feeds from kodi-streaming-charts over HTTPS. It has no write access to that repository. No Stremio account, debrid settings or watchlists are used.

The workflow builds twice daily at 04:43 and 16:43 UTC. Set TMDB_API_KEY in this repository's Actions secrets to a TMDB v3 API key or read access token and run Publish Stremio catalogs. Only public catalog data is deployed.

[Stremio manifest](https://flyinglinguinecoder.github.io/stremio-streaming-charts/manifest.json) (available after the first successful deployment)

* Trending Movies uses TMDB's weekly rankings and excludes unreleased titles.
* Trending TV Shows uses the weekly TV rankings and excludes animation.
* Upcoming Movie Premieres uses US subscription dates from the public movie feed.
* Upcoming TV Premieres checks the US subscription provider, IMDb identity and TMDB season date against the supplied schedule. The series being carried in the US does not independently confirm a US season premiere. This may omit new shows.

If a feed fails or a catalog has no eligible titles, the previous deployment remains live. Posters use TMDB and titles link by IMDb ID. Streaming availability data provided by JustWatch via TMDB.

This product uses the TMDB API but is not endorsed or certified by TMDB.

