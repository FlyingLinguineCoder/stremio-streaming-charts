# US Streaming Premieres

[Stremio manifest](https://flyinglinguinecoder.github.io/stremio-streaming-charts/manifest.json)

This standalone catalog add-on reads public movie and TV premiere dates from kodi-streaming-charts over HTTPS. It has no write access to the source project. No API key, Stremio login, debrid settings or watchlists are used. Weekly discovery remains with the user's metadata provider.

GitHub Actions builds at 04:43 and 16:43 UTC. Movie dates come from the US subscription feed. Cinemeta and IMDb provide identity and poster matches. Only unique exact-name matches within two years of the premiere are included. A match is not proof of identity.

TV schedules adapted from [TVmaze](https://www.tvmaze.com/) under [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/). TV titles must match the IMDb ID, first episode, season, date and US web channel. Global-only schedules are omitted. A failed or empty build leaves the prior deployment in place.
