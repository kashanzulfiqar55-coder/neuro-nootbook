# NEURO·NOTEBOOK (Mini NotebookLM)

Cyber-style, 3-panel (Sources | Chat | Studio) Gen AI app built with Streamlit + Gemini API.

## Features
1. **YouTube Summarizer / Chat**: paste any video or long podcast link, get timestamped answers
2. **Source-grounded chat**: answers only from your sources, with citations (no hallucination)
3. **PDF + pasted text sources**: page-level citations
4. **Studio**: Summary, Briefing Doc, FAQ, Quiz, Timeline, Mind Map

Long podcasts (3-4 hours) are handled by automatic chunked condensing.

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```
Get a free key at https://aistudio.google.com/apikey and paste it in the sidebar
(or set the `GEMINI_API_KEY` environment variable). Never commit your key to GitHub.

## Note
YouTube transcripts work only for videos that have captions.

## If YouTube blocks transcripts
Cloud servers are often blocked by YouTube. The app automatically falls back to Gemini's
built-in YouTube video understanding (public videos only). You can also paste a transcript
manually in the Text tab.
