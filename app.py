import datetime
import os
import re
import tempfile
import urllib.parse
import edge_tts
import gradio as gr
import psutil
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

# 1. Load Qwen 2.5 1.5B Instruct (Fast & reliable on Hugging Face Free CPU)
MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
print("Loading JARVIS brain...")
tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(
    MODEL_ID,
    torch_dtype=torch.float32,
    device_map="cpu"
)

# Whisper tiny for iPad voice input
asr_pipe = pipeline("automatic-speech-recognition", model="openai/whisper-tiny.en", device="cpu")

SYSTEM_PROMPT = (
    "You are JARVIS, an ultra-capable AI assistant. "
    "RULE 1: You MUST address the user as 'Sir' in EVERY SINGLE response without exception. "
    "RULE 2: Keep your responses concise, sharp, witty, and conversational (1-2 sentences). "
    "RULE 3: Never output markdown formatting, bullet points, code blocks, or asterisks."
)

# 2. Guarantee "Sir" is in EVERY reply
def enforce_sir(text):
    clean = re.sub(r"[*#`]", "", str(text)).strip()
    if not clean:
        return "At your service, Sir."
    if "sir" not in clean.lower():
        clean = clean.rstrip(".!? ")
        clean = f"{clean}, Sir."
    return clean

# 3. Async British JARVIS Voice
async def text_to_speech(text):
    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp_path = tmp.name
        tmp.close()
        communicate = edge_tts.Communicate(text, voice="en-GB-RyanNeural", rate="+5%")
        await communicate.save(tmp_path)
        return tmp_path
    except Exception as e:
        print(f"TTS Error: {e}")
        return None

# 4. Adapted Tools
def get_system_info():
    awst = datetime.timezone(datetime.timedelta(hours=8))
    now = datetime.datetime.now(awst).strftime("%I:%M %p on %A, %B %d")
    cpu = psutil.cpu_percent(interval=0.2)
    ram = psutil.virtual_memory().percent
    return {
        "time": now,
        "cpu_usage": f"{cpu}%",
        "ram_usage": f"{ram}%"
    }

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

# 5. Main Async JARVIS Logic
async def jarvis_respond(user_text, audio_path, speak_enabled, history):
    if history is None:
        history = []

    # Transcribe iPad microphone input safely
    if audio_path is not None and os.path.exists(audio_path) and os.path.getsize(audio_path) > 1000:
        try:
            transcribed = asr_pipe(audio_path).get("text", "").strip()
            if transcribed:
                user_text = transcribed
        except Exception as e:
            print(f"Mic transcription error: {e}")

    if not user_text or not user_text.strip():
        return history, None, "", None

    cmd = user_text.strip()
    lower_cmd = cmd.lower()

    # Exact system status / time queries
    system_phrases = [
        "what time", "current time", "what is the time", "what's the time",
        "system status", "cpu usage", "ram usage", "system info"
    ]
    if any(phrase in lower_cmd for phrase in system_phrases):
        info = get_system_info()
        raw_reply = f"It is currently {info['time']}, Sir. Cloud CPU usage is at {info['cpu_usage']} and RAM is at {info['ram_usage']}."
    elif lower_cmd.startswith(("open ", "search ")) and len(cmd.split(" ", 1)) > 1:
        parts = cmd.split(" ", 1)
        target = parts.pop().strip()
        link = generate_web_link(target)
        raw_reply = f"I have prepared the link for {target}, Sir: {link}"
    else:
        # Build conversation history safely
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for msg in history[-6:]:
            if isinstance(msg, dict) and "role" in msg and "content" in msg:
                messages.append({"role": msg["role"], "content": str(msg["content"])})
        messages.append({"role": "user", "content": cmd})

        text_input = tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        model_inputs = tokenizer([text_input], return_tensors="pt").to("cpu")

        with torch.no_grad():
            generated_ids = model.generate(
                **model_inputs,
                max_new_tokens=100,
                temperature=0.7,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id
            )

        trimmed_ids = [
            output_ids[len(input_ids):]
            for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
        ]
        decoded_list = tokenizer.batch_decode(trimmed_ids, skip_special_tokens=True)
        raw_reply = next(iter(decoded_list), "At your service, Sir.").strip()

    # Guarantee "Sir" is in every single response
    reply = enforce_sir(raw_reply)

    history.append({"role": "user", "content": cmd})
    history.append({"role": "assistant", "content": reply})

    # Generate voice if Speak Out Loud is enabled
    voice_file = await text_to_speech(reply) if speak_enabled else None

    return history, voice_file, "", None

# 6. iPad Touch Interface
with gr.Blocks(title="J.A.R.V.I.S. AI") as demo:
    gr.Markdown("# J.A.R.V.I.S. System Interface")
    gr.Markdown("At your service, Sir. Speak into your iPad microphone or type a command below.")

    speak_toggle = gr.Checkbox(value=True, label="Speak Replies Out Loud (JARVIS British Voice)")
    chatbot = gr.Chatbot(height=360, label="JARVIS Log", type="messages")
    audio_out = gr.Audio(label="JARVIS Voice Output", autoplay=True, interactive=False)

    with gr.Row():
        txt_input = gr.Textbox(
            placeholder="Give an order, Sir...",
            show_label=False,
            scale=4
        )
        mic_input = gr.Audio(sources=["microphone"], type="filepath", label="Tap to Speak", scale=2)

    send_btn = gr.Button("Send to JARVIS, Sir", variant="primary")

    send_btn.click(
        fn=jarvis_respond,
        inputs=[txt_input, mic_input, speak_toggle, chatbot],
        outputs=[chatbot, audio_out, txt_input, mic_input]
    )
    txt_input.submit(
        fn=jarvis_respond,
        inputs=[txt_input, mic_input, speak_toggle, chatbot],
        outputs=[chatbot, audio_out, txt_input, mic_input]
    )

demo.queue()
demo.launch()
