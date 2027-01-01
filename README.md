# Arc Forge legal documents

Read the [current documents](https://arcforge.au/legal) or download a [release](https://github.com/arcforgelabs/legal/releases).
The Markdown in this repository is the source for both the website and the A4 PDFs.

| Document | Editions |
| --- | --- |
| [Terms](https://arcforge.au/terms) | [History](editions/terms) |
| [Privacy](https://arcforge.au/privacy) | [History](editions/privacy) |
| [Acceptable use](https://arcforge.au/legal/use) | [History](editions/legal/use) |
| [Data processing agreement](https://arcforge.au/legal/dpa) | [History](editions/legal/dpa) |
| [Subprocessors](https://arcforge.au/legal/subprocessors) | [History](editions/legal/subprocessors) |
| [Privacy choices](https://arcforge.au/legal/choices) | [History](editions/legal/choices) |

History starts with the public pages immediately before version 1.0.
The previous data processing agreement was a draft. The signed version applies.
Publication does not record customer acceptance. Never submit private information,
signed agreements or customer records here.

## Rebuild

Use Python 3.14 in a clean virtual environment.

```sh
python -m pip install --only-binary=:all: -r requirements.txt
python make_pdfs.py
python make_pdfs.py --check
python check.py
python export.py
```

The generator builds the current HTML under docs/, the edition index and the PDFs.
It uses the Arc Forge mark and print colours from the light theme. The privacy
switch works on the website only. The PDF never records the setting.

## Publish a new edition

1. Copy the latest Markdown for the affected document to a higher major.minor
   filename. Change the matching version label. Review the wording, dates and
   notice requirements. Keep every published edition intact.
2. Use a title, level-two section labels, level-three headings and paragraphs.
   Use pipe tables. The website adds the controls to the privacy details section.
   The horizontal rule on the subprocessors page starts the wide table.
3. Run the rebuild above with `python check.py --update` before the final check.
   Review the rendered pages and PDFs. Keep the existing renderer for older
   editions if print styles change.
4. Open a pull request. GitHub checks the history and reproduces every file.
   A merge to main publishes a bundle tagged with the full commit ID.

## Use a release

Pin the reviewed release and verify the SHA-256 before unpacking legal.zip.
The website uses the complete bundle. Other services can use just
legal-release.json to check the live pages. Run `python export.py --check PATH`
to compare a website checkout. A release may precede the website update.
