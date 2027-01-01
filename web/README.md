# DropConvert as a web page (phones and computers, a first trial)

A page, no server: Photos to PDF, Convert images (pictures or PDF pages to PNG, JPG, WebP or HEIC), Merge, Split, Compress, PDF to text, Password, Zip & unzip, Video & GIF, and View/Edit PDF, with Quick Convert on top. Files are handled in the browser and
never sent anywhere (the page's own security rule only lets it talk to where it came from). Works offline after the first
visit and can be put on the home screen.

- **Try it:** `python web/serve.py`, then http://localhost:8124
- **Files:** `app.js` (screens and tools), `worker.js` (PDF work, with MuPDF), `merge.js` (joining PDFs without losing
  forms, notes, bookmarks, links, attachments or layers), `words.js` (the languages: keep the wording the same as `languages.txt`), `video.js` and `gif.js` (video and GIF, our
  own code), `sw.js` (offline copy: raise `V` whenever any file changes, or phones keep the old one; `app.js` then loads the new one at once if nothing was started, `tests/update_test.py`), `look.js` (light or dark, and loading
  again when a file got lost), `desk.js` (the computer layout and the Windows app spot),
  `crisp.js` and `icons.js` (copied from `next/ui`; `crisp.js` also gives each icon a whole number of screen dots), `lib/` (MuPDF 1.28.6 from npm, AGPL-3.0, unchanged), jSquash's WebP 1.5.0 and elheif 0.1.0 (HEIC), unchanged too.
- **Convert images:** PNG is first in the row by design; it starts on JPG, or PNG when only JPGs are added. A picture that's already right goes through untouched. `convert.js` makes WebP in
  Safari, and opens and makes HEIC everywhere (its two libraries load only when needed); TIFF and JPEG 2000 are opened by MuPDF. Credits: `lib/CREDITS.txt`. `tests/convert_test.py` checks it all.
- **Crop and Rotate (photos):** `crop.js`. What was picked is kept beside the photo (`f.fix`) and done while exporting, so the photo itself is never touched. `tests/crop_test.py phone` (or `computer`) compares what comes out dot for dot.
- **Video to GIF:** only lengths that fit the video are offered; a strip of small pictures has a frame round the part that's used, and the video plays just that part, over and over (`trimmer` in `video.js`). With motion switched
  off on the device it waits for a tap. `tests/video_test.py phone` (or `computer`) checks it.
- **A video's sound:** in Video & GIF, "Make: Sound". From an MP4 or MOV it's taken out untouched as an M4A (`soundTrack`, `m4a` in `video.js`), a WAV if asked; from anything else the browser can play, a WAV. The whole
  sound, never played until asked for. No library. `tests/sound_test.py phone` (or `computer`) checks it; it needs `next/ffmpeg/ffmpeg.exe` to make its videos.
- **How GIFs stay small and good (`gif.js`):** a picture only holds what really changed (noise is left alone, unless it keeps pointing the same way: a slow change), 255 colours fitted to the clip, a new set for a scene they
  don't suit, and a colour that looks the same may take another's place if that packs better. Longer than 10 seconds: 10 pictures a second instead of 12.5; very big ones are squeezed a bit harder.
- **Order of the tools:** on phones Convert images, Photos to PDF and View/Edit PDF come first (the owner's pick); on a computer it's the Windows app's order, View/Edit PDF last.
- **Quick Convert:** `quick.js`. Any file goes in; it looks at the file's first bytes, offers what that can become, and lets the tool that already makes it do the work.
- **A photo's date and place:** `meta.js`, our own code. A converted photo keeps when it was taken and with what; the place only with "Keep the location" on (it shows only for a photo that has one). `tests/meta_test.py` checks it.
- **Zip & unzip:** `zip.js` (the screen) and `arc.js` (the work, in a worker). ZIPs, locked ones too, are our own code; RAR, 7Z and TAR go through `lib/libarchive.wasm`, fetched only when one is opened.
- **Taking a file off:** an X beside every single file, "Clear" over a list (`letGo` in `app.js`). Work that isn't saved is asked about, in the Windows app's words (`mayLeave`). `tests/off_test.py phone` (or `computer`) walks through all of it.
- **View/Edit PDF:** `view.js` (the screen) and `edit` in `worker.js` (what goes into the PDF). Read, zoom, find; text, highlights, notes, drawings, ticks, a signature (drawn, or a picture of one with its
  paper taken off); forms; turn, move, delete, number and blank pages. As in the Windows app, highlights and notes are real ones. On a phone the tools stay at the bottom by design; on a computer it's laid out like the app.
  Rotate turns the picked pages; "Rotate all" pops up after it until another page is picked, with Undo (the owner's pick). Page numbers show with the same white pill on dark pages as in the saved PDF.
  Letters the PDF's plain font lacks go in as a sharp picture. Changing a PDF's own words, redacting and reading scans are left to the Windows app. Tests: `view_test.py` (used as a person would), `marks_test.py` (every mark
  on turned and cropped pages), `sign_test.py`, `view_mess.py 3` (random use while the window changes size), `view_speed.py phone` (with 400 pages).
- **Insert (View/Edit PDF):** pages from other PDFs, or photos, after the picked page (`insert` in `view.js`, `join` in `worker.js`). They're put at the end of the file and only shown elsewhere, so undo is just the order; if they're all taken out again, the PDF as it was before is what's saved. `tests/insert_test.py phone` (or `computer`).
- **Compress, PDF to text, Password:** they follow the Windows app: the same picture sizes (1600 px, quality 75), page numbers (a white pill where the page is busy; now in View/Edit PDF),
  text file and AES-256. `tests/pages_test.py phone` (or `computer`) checks them.
- **Look:** colours are the app's `THEMES`, icons its `icons.js`; both gears are its `cog`. Settings is short by design (a few rows, "System default"), and closes with an X, as in the app.
- **Tests:** `python web/tests/web_test.py` (all of it, on a hidden Chrome with a throwaway profile, once more with the server
  off), `tests/shots.py` (screenshots, and a 320-wide phone). `tests/lang_test.py de` walks every
  screen in a language (nothing left in English, nothing cut off); `tests/lang_shot.py` pictures them; `tests/every_size.py de phone` (or `computer`)
  checks every screen at 42 window sizes; `tests/small_shots.py` pictures the smallest; `tests/crisp_test.py 1.25` measures
  every icon on a browser at that display size; `tests/first_visit.py 30 lose` loses a file
  at each visit (the page has to recover). `tests/make_samples.py` makes the samples except `Beach clip.mp4` and `A day outside.mp4`.
- **Design choices:** "Get the full app, free" on the Windows card; start screen A (a list), headed "Add your files"; MuPDF; video to GIF and back; the slim home screen
  tip under the tools, on phones only, gone for good after the X or once added.

Known limits
- Not tried on a real phone yet. iPhone is the one to check: Files picker, Save or share, stepping through a video, adding to
  the home screen.
- Merge: if two forms use the same name for a box, the second is renamed ("name 2") so they don't fill in together. The hidden
  reading order for screen readers is only kept from the first PDF, and digital signatures (certificates) stop being valid.
- Languages: English, Spanish, French, German and Portuguese, from the browser's setting or picked in Settings. Any other
  language shows English, which the browser can offer to translate.
- GIF to MP4 needs a browser that can write H.264 (Chrome, Safari 16.4 or newer).

## On a computer

From 980 px wide and 540 high the same page is laid out like the Windows app (`desk.js`, and the last part of `app.css`); under
that it's the phone layout, also for a phone on its side. Resizing across the line keeps files, choices, names and signatures.
Tests: `tests/desk_test.py` (use, sizes, resize, folder, device).

On a Windows PC the sidebar always has a small card with the download (`winSide` in `desk.js`; one line in a very low window).
The Windows app is only mentioned where it helps (`desk_test.py device`): on a Windows PC a card with the download, by design
under the drop area until files are added; on phones and tablets one quiet line at the bottom, to the project page. A Mac,
Linux or anything unknown hears nothing of it. The X hides it for good, and Settings keeps a link, on those same devices.

## Going online

- **These belong online, and nothing else:** `index.html`, the pages for searches (`heic-to-jpg.html` and the others, made from it by `tools/pages.py`: run that again after any change to `index.html`), `app.css`, `app.js`, `quick.js`, `zip.js`, `arc.js`, `desk.js`, `look.js`, `crisp.js`, `icons.js`,
  `words.js`, `video.js`, `gif.js`, `worker.js`, `merge.js`, `sw.js`, `manifest.webmanifest`, `archivo.ttf`, `img/`, `lib/`,
  and for search engines `robots.txt` and `sitemap.xml` (`img/share.png` is the picture shown with a shared link).
  Not `tests/`, `serve.py` or this file (they're source, not needed on the site).
- **Its address:** https://dropconvert.github.io/. Every path is relative, so it works at the top of an address and in a subfolder
  alike: the offline copy covers just its own folder, and the home screen app starts there (`desk_test.py folder` checks the
  subfolder, with the server off too; the other tests run at the top).
- **The links need the Windows app posted first:** the download is https://github.com/dropconvert/dropconvert/releases/latest/download/dropconvert-setup.exe, and Settings
  links the source code at the project page, so this folder's source has to be in that repository (the AGPL asks for it; so
  does MuPDF's: `lib/` is mupdf 1.28.6 from npm, unchanged, source at github.com/ArtifexSoftware/mupdf.js).
- `archivo.ttf` is under the OFL, whose text goes with it: `lib/Archivo-OFL.txt`.
