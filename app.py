import asyncio
import datetime
import os
import re
import tempfile
import urllib.parse
import edge_tts
import psutil
import requests
import streamlit as st

st.set_page_config(page_title="J.A.R.V.I.S. AI", page_icon="🤖", layout="centered")

SYSTEM_PROMPT = (
    "You are JARVIS, an ultra-capable AI assistant. "
    "RULE 1: You MUST address the user as 'Sir' in EVERY SINGLE response without exception. "
    "RULE 2: Keep your responses concise, sharp, witty, and conversational (1-2 sentences). "
    "RULE 3: Never output markdown formatting, bullet points, code blocks, or asterisks."
)

# 1. Guarantee "Sir" is in EVERY reply
def enforce_sir(text):
    clean = re.sub(r"[*#`]", "", str(text)).strip()
    if not clean:
        return "At your service, Sir."
    if "sir" not in clean.lower():
        clean = clean.rstrip(".!? ")
        clean = f"{clean}, Sir."
    return clean

# 2. British JARVIS Voice
async def generate_tts(text):
    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp_path = tmp.name
        tmp.close()
        communicate = edge_tts.Communicate(text, voice="en-GB-RyanNeural", rate="+5%")
        await communicate.save(tmp_path)
        return tmp_path
    except Exception:
        return None

def text_to_speech(text):
    return asyncio.run(generate_tts(text))

# 3. Perth AWST Time & System Tools
def get_system_info():
    awst = datetime.timezone(datetime.timedelta(hours=8))
    now = datetime.datetime.now(awst).strftime("%I:%M %p on %A, %B %d")
    cpu = psutil.cpu_percent(interval=0.2)
    ram = psutil.virtual_memory().percent
    return {"time": now, "cpu_usage": f"{cpu}%", "ram_usage": f"{ram}%"}

def generate_web_link(query_or_url):
    q = query_or_url.strip()
    if q.startswith(("http://", "https://")):
        return q
    elif "." in q and " " not in q:
        return f"https://{q}"
    elif q.lower() in ["youtube", "gmail", "github", "reddit", "netflix", "spotify", "twitch", "discord"]:
        return f"https://www.{q.lower()}.com"
    else:
        return f"https://google.com{urllib.parse.quote(q)}"

# 4. Lightweight Cloud AI Brain (Zero RAM crash)
def ask_jarvis_brain(history, user_cmd):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for msg in history[-6:]:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": user_cmd})

    try:
        resp = requests.post(
            "https://pollinations.ai",
            json={"messages": messages, "model": "openai"},
            timeout=15
        )
        if resp.status_code == 200 and resp.text.strip():
            return resp.text.strip()
    except Exception:
        pass
    return "My cloud neural link is momentarily busy, but I am still at your service, Sir."

def process_command(cmd, history):
    lower_cmd = cmd.lower()
    system_phrases = [
        "what time", "current time", "what is the time", "what's the time",
        "system status", "cpu usage", "ram usage", "system info"
    ]
    if any(phrase in lower_cmd for phrase in system_phrases):
        info = get_system_info()
        raw_reply = f"It is currently {info['time']}, Sir. Cloud CPU usage is at {info['cpu_usage']} and RAM is at {info['ram_usage']}."
    elif lower_cmd.startswith(("open ", "search ")) and len(cmd.split(" ", 1)) > 1:
        target = cmd.split(" ", 1)[1].strip()
        link = generate_web_link(target)
        raw_reply = f"I have prepared the link for {target}, Sir: {link}"
    else:
        raw_reply = ask_jarvis_brain(history, cmd)

    return enforce_sir(raw_reply)

# 5. iPad Touch & Voice UI
st.title("🤖 J.A.R.V.I.S. System Interface")
st.caption("At your service, Sir. Type a command or use your iPad keyboard dictation mic.")

speak_enabled = st.toggle("Speak Replies Out Loud (JARVIS British Voice)", value=True)

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": "Systems online and ready for your presentation, Sir."}
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])

if prompt := st.chat_input("Give an order, Sir..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Processing, Sir..."):
            reply = process_command(prompt, st.session_state.messages[:-1])
            st.write(reply)
            if speak_enabled:
                audio_file = text_to_speech(reply)
                if audio_file and os.path.exists(audio_file):
                    st.audio(audio_file, format="audio/mp3", autoplay=True)

    st.session_state.messages.append({"role": "assistant", "content": reply})
