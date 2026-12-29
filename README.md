# open-voices

**Open Voices** is a commercially licensable catalogue of consent-verified African-accented English voice samples, tagged by country, ethnic group, first language, gender and age band across Africa's 54 countries, with provenance on every file.

This repository holds the **Open Voices website**: the commercial Open Voices landing page, a zero-build static site prepared for [Firebase Hosting](https://firebase.google.com/docs/hosting). The website lives in its own self-contained folder, `website/`.

Note: `field-recorder-app` and `openvoices-service` have moved to the separate private repository https://github.com/blackboxmerkle-core/open-voices-commercial, and `library-app` is fully standalone.

## Repository layout

```
.
├── LICENSE              # Apache-2.0
├── README.md
├── library-app/         # The fully standalone server-hosted library app
└── website/             # The commercial Open Voices landing page
    ├── firebase.json    # Firebase Hosting configuration (serves website/public/)
    └── public/
        ├── index.html   # Landing page
        ├── styles.css   # Responsive, mobile-first styles
        ├── script.js    # Progressive enhancement (mobile nav, buyer tabs, copy button)
        ├── favicon.svg
        └── fonts/       # Self-hosted fonts (SIL Open Font License; see OFL-*.txt)
```

The page works without JavaScript: the buyer panels are shown as stacked cards, and the navigation is shown in full.

## Preview locally

No build step is needed. From the repository root, change into `website/` and serve its `public/` folder with any static server:

```bash
cd website
python3 -m http.server 8080 --directory public
```

Then open <http://localhost:8080>.

To preview with Firebase's own hosting emulator (optional), run this from `website/`:

```bash
cd website
npx firebase-tools serve --only hosting
```

## Deploy to Firebase Hosting

Run every Firebase command from the `website/` folder, which contains `firebase.json`.

1. Install the Firebase CLI (once):

   ```bash
   npm install -g firebase-tools
   ```

2. Sign in:

   ```bash
   firebase login
   ```

3. Change into the website folder:

   ```bash
   cd website
   ```

4. Connect it to your Firebase project, either:

   ```bash
   firebase use --add
   ```

   or, if you prefer the setup wizard (choose **Hosting**, keep `public` as the public directory, do **not** configure it as a single-page app, and do **not** overwrite `public/index.html`):

   ```bash
   firebase init hosting
   ```

5. Deploy:

   ```bash
   firebase deploy --only hosting
   ```

Firebase prints the Hosting URL when the deploy finishes.

## Licence

The repository is licensed under the [Apache License 2.0](LICENSE). The self-hosted typefaces (Fraunces, Source Sans 3 and IBM Plex Mono) are licensed under the SIL Open Font License 1.1; see the `OFL-*.txt` files in `website/public/fonts/`.
