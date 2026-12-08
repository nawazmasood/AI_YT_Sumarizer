import re
import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

st.set_page_config(page_title="YouTube Summarizer", page_icon="🎬")
st.title("🎬 YouTube Video Summarizer")

MODEL = "llama-3.3-70b-versatile"
MAX_CHARS = 12000

# --- Sidebar: API key ---
with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input("Enter your API key", type="password")
    st.caption("Get a free key at console.groq.com")


# --- Helpers ---
def get_video_id(url):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


def get_transcript(video_id):
    fetched = YouTubeTranscriptApi().fetch(video_id, languages=["en"])
    return " ".join(snippet.text for snippet in fetched)


def ask_groq(messages):
    client = Groq(api_key=api_key)
    response = client.chat.completions.create(model=MODEL, messages=messages)
    return response.choices[0].message.content


# --- Memory between reruns ---
if "transcript" not in st.session_state:
    st.session_state.transcript = ""
    st.session_state.summary = ""
    st.session_state.chat = []

# --- Input + Summarize ---
link = st.text_input("YouTube link")
pasted = st.text_area("...or paste a transcript here", height=150)

if st.button("Summarize"):
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
    else:
        try:
            if pasted.strip():
                text = pasted
            else:
                video_id = get_video_id(link)
                if not video_id:
                    raise ValueError("That doesn't look like a valid YouTube link.")
                with st.spinner("Fetching transcript..."):
                    text = get_transcript(video_id)

            st.session_state.transcript = text[:MAX_CHARS]
            prompt = (
                "Summarize this YouTube video transcript in markdown with three sections:\n"
                "## Overview\n(2-3 sentences)\n"
                "## Key Points\n(5-8 bullet points)\n"
                "## Conclusion\n(2-3 sentences)\n\n"
                "Transcript:\n" + st.session_state.transcript
            )
            with st.spinner("Summarizing..."):
                st.session_state.summary = ask_groq([{"role": "user", "content": prompt}])
            st.session_state.chat = []
        except Exception as e:
            st.error(f"Something went wrong: {e}")

# --- Summary + follow-up chat ---
if st.session_state.summary:
    st.markdown(st.session_state.summary)
    st.divider()
    st.subheader("💬 Ask about the video")

    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    question = st.chat_input("Ask a follow-up question")
    if question:
        st.session_state.chat.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        system = {
            "role": "system",
            "content": "Answer questions using only this video transcript. "
                       "If the answer isn't in it, say so.\n\n" + st.session_state.transcript,
        }
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    answer = ask_groq([system] + st.session_state.chat)
                except Exception as e:
                    answer = f"Error: {e}"
            st.markdown(answer)
        st.session_state.chat.append({"role": "assistant", "content": answer})
