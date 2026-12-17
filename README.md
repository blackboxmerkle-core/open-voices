# open-voices

This is the open voices pilot repository.

**Open Voices** is an open-source, non-commercial, consent-verified dataset and benchmark of African-accented English. Recordings are tagged by country, ethnic group, first language, gender and adult age band, with verifiable provenance on every file.

This repository currently contains the **public landing page**: a zero-build static site, prepared for [Firebase Hosting](https://firebase.google.com/docs/hosting).

## Repository layout

```
.
├── firebase.json        # Firebase Hosting configuration (serves public/)
├── LICENSE              # Apache-2.0
├── README.md
└── public/
    ├── index.html       # Landing page
    ├── styles.css       # Responsive, mobile-first styles
    ├── script.js        # Progressive enhancement (mobile nav, pilot country tabs, copy button)
    ├── favicon.svg
    └── fonts/           # Self-hosted fonts (SIL Open Font License; see OFL-*.txt)
```

The page works without JavaScript: the pilot country panels are shown as stacked cards, and the navigation is shown in full.

## Preview locally

No build step is needed. Serve the `public/` folder with any static server, for example:

```bash
python3 -m http.server 8080 --directory public
```

Then open <http://localhost:8080>.

To preview with Firebase's own hosting emulator (optional):

```bash
npx firebase-tools serve --only hosting
```

## Deploy to Firebase Hosting

1. Install the Firebase CLI (once):

   ```bash
   npm install -g firebase-tools
   ```

2. Sign in:

   ```bash
   firebase login
   ```

3. Connect this folder to your Firebase project, either:

   ```bash
   firebase use --add
   ```

   or, if you prefer the setup wizard (choose **Hosting**, keep `public` as the public directory, do **not** configure it as a single-page app, and do **not** overwrite `public/index.html`):

   ```bash
   firebase init hosting
   ```

4. Deploy:

   ```bash
   firebase deploy --only hosting
   ```

Firebase prints the Hosting URL when the deploy finishes.

## Licence

The repository is licensed under the [Apache License 2.0](LICENSE). The self-hosted typefaces (Fraunces, Source Sans 3 and IBM Plex Mono) are licensed under the SIL Open Font License 1.1; see the `OFL-*.txt` files in `public/fonts/`.
