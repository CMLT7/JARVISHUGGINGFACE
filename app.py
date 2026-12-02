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

# 1. Time-based Greeting (Perth / AWST)
def get_jarvis_greeting():
    awst = datetime.timezone(datetime.timedelta(hours=8))
    hour = datetime.datetime.now(awst).hour
    if hour < 12:
        return "Good morning, Sir."
    elif hour < 18:
        return "Good afternoon, Sir."
    else:
        return "Good evening, Sir."

# 2. Guarantee "Sir" is in EVERY reply
def enforce_sir(text):
    clean = re.sub(r"[*#`]", "", str(text)).strip()
    if not clean:
        return "At your service, Sir."
    if "sir" not in clean.lower():
        clean = clean.rstrip(".!? ")
        clean = f"{clean}, Sir."
    return clean

# 3. British JARVIS Voice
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
    try:
        return asyncio.run(generate_tts(text))
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop.run_until_complete(generate_tts(text))

# 4. Perth AWST Time & System Tools
def get_system_info():
    awst = datetime.timezone(datetime.timedelta(hours=8))
    now = datetime.datetime.now(awst).strftime("%I:%M %p on %A, %B %d")
    cpu = psutil.cpu_percent(interval=0.2)
    ram = psutil.virtual_memory().percent
    return {"time": now, "cpu_usage": f"{cpu}%", "ram_usage": f"{ram}%"}

KNOWN_SITES = {
    "google": "https://google.com",
    "youtube": "https://youtube.com",
    "gmail": "https://google.com",
    "google drive": "https://google.com",
    "drive": "https://google.com",
    "google docs": "https://google.com",
    "docs": "https://google.com",
    "google slides": "https://google.com",
    "slides": "https://google.com",
    "classroom": "https://google.com",
    "google classroom": "https://google.com",
    "github": "https://github.com",
    "streamlit": "https://streamlit.io",
    "chatgpt": "https://chatgpt.com",
    "openai": "https://openai.com",
    "wikipedia": "https://wikipedia.org",
    "wiki": "https://wikipedia.org",
    "reddit": "https://reddit.com",
    "netflix": "https://netflix.com",
    "spotify": "https://spotify.com",
    "twitch": "https://twitch.tv",
    "discord": "https://discord.com",
    "instagram": "https://instagram.com",
    "tiktok": "https://tiktok.com",
    "x": "https://x.com",
    "twitter": "https://x.com",
    "facebook": "https://facebook.com",
    "linkedin": "https://linkedin.com",
    "amazon": "https://amazon.com.au",
    "ebay": "https://ebay.com.au",
    "canva": "https://canva.com",
    "kahoot": "https://kahoot.it",
    "quizlet": "https://quizlet.com",
    "desmos": "https://desmos.com",
    "wolfram": "https://wolframalpha.com",
    "wolfram alpha": "https://wolframalpha.com",
    "maps": "https://google.com",
    "google maps": "https://google.com",
    "weather": "https://bom.gov.au",
    "bom": "https://bom.gov.au",
    "abc": "https://abc.net.au",
    "news": "https://abc.net.au",
    "roblox": "https://roblox.com",
    "minecraft": "https://minecraft.net",
    "steam": "https://steampowered.com",
    "apple": "https://apple.com",
    "microsoft": "https://microsoft.com",
}

def generate_web_link(query_or_url):
    q = query_or_url.strip().rstrip(".!?")
    lower_q = q.lower()

    clean_key = re.sub(r"^(the\s+)", "", lower_q)
    clean_key = re.sub(r"\s+(website|site|page)$", "", clean_key).strip()

    if lower_q.startswith(("http://", "https://")):
        return q, q
    elif clean_key in KNOWN_SITES:
        return KNOWN_SITES[clean_key], clean_key.title()
    elif "." in clean_key and " " not in clean_key:
        return f"https://{clean_key}", clean_key
    else:
        return f"https://google.com{urllib.parse.quote(q)}", f"Google Search: {q}"

# 5. OpenRouter Cloud AI Brain with Multi-Model Fallback
def ask_jarvis_brain(history, user_cmd):
    try:
        api_key = st.secrets.get("OPENROUTER_API_KEY", "").strip()
    except Exception:
        api_key = ""

    if not api_key:
        return "My OpenRouter API key is missing from Streamlit Secrets, Sir."

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    for msg in history[-6:]:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": user_cmd})

    models_to_try = [
        "meta-llama/llama-3.3-70b-instruct:free",
        "google/gemma-3-27b-it:free",
        "openrouter/free",
    ]

    last_error = "Unknown error"
    for model_id in models_to_try:
        try:
            resp = requests.post(
                "https://openrouter.ai",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model_id,
                    "messages": messages,
                },
                timeout=20,
            )
            if resp.status_code == 200:
                data = resp.json()
                choices = data.get("choices", [])
                if choices and "message" in choices[0]:
                    reply = choices[0]["message"].get("content", "").strip()
                    if reply:
                        return reply
            else:
                last_error = f"HTTP {resp.status_code}"
        except Exception as e:
            last_error = type(e).__name__

    return f"My neural link hit a snag ({last_error}), Sir."

def process_command(cmd, history):
    lower_cmd = cmd.lower().strip()
    system_phrases = [
        "what time", "current time", "what is the time", "what's the time",
        "system status", "cpu usage", "ram usage", "system info"
    ]
    if any(phrase in lower_cmd for phrase in system_phrases):
        info = get_system_info()
        raw_reply = f"It is currently {info['time']}, Sir. Cloud CPU usage is at {info['cpu_usage']} and RAM is at {info['ram_usage']}."
        return enforce_sir(raw_reply), None, None

    nav_match = re.match(r"^(?:open|go to|launch|visit|search for|search|google|look up)\s+(.+)$", lower_cmd)
    if nav_match:
        prefix_len = len(cmd) - len(nav_match.group(1))
        target = cmd[prefix_len:].strip()
        url, label = generate_web_link(target)
        if lower_cmd.startswith(("search", "google", "look up")):
            raw_reply = f"I have pulled up the search results for {target}, Sir."
        else:
            raw_reply = f"Opening {label} for you now, Sir."
        return enforce_sir(raw_reply), url, f"🌐 Open {label}"

    raw_reply = ask_jarvis_brain(history, cmd)
    return enforce_sir(raw_reply), None, None

# 6. iPad Touch & Voice UI
st.title("🤖 J.A.R.V.I.S. System Interface")
st.caption("At your service, Sir. Type a command or use your iPad keyboard dictation mic.")

speak_enabled = st.toggle("Speak Replies Out Loud (JARVIS British Voice)", value=True)

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": get_jarvis_greeting()}
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.write(msg["content"])
        if msg.get("url"):
            st.link_button(msg.get("label", "🌐 Open Link"), msg["url"])

if prompt := st.chat_input("Give an order, Sir..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.write(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Processing, Sir..."):
            reply, url, label = process_command(prompt, st.session_state.messages[:-1])
            st.write(reply)
            if url:
                st.link_button(label, url)
            if speak_enabled:
                audio_file = text_to_speech(reply)
                if audio_file and os.path.exists(audio_file):
                    st.audio(audio_file, format="audio/mp3", autoplay=True)
                    try:
                        os.remove(audio_file)
                    except Exception:
                        pass

    st.session_state.messages.append({
        "role": "assistant",
        "content": reply,
        "url": url,
        "label": label
    })
