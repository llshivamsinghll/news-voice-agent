import asyncio
import logging
import json
from datetime import datetime
from dotenv import load_dotenv

from livekit.agents import AgentSession, RoomInputOptions
from livekit import agents
from livekit.plugins import groq, deepgram, silero

from agents.triage_agent import TriageAgent, NewsSession

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger("news_agent")


async def entrypoint(ctx: agents.JobContext):
    await ctx.connect()
    logger.info(f"Room joined: {ctx.room.name}")

    session = AgentSession[NewsSession](
        stt=deepgram.STT(),
        llm=groq.LLM(model="llama-3.3-70b-versatile"),
        tts=deepgram.TTS(model="aura-asteria-en"),
        vad=silero.VAD.load(),
        userdata=NewsSession(),
    )

    # ── Transcription tracking ──
    @session.on("conversation_item_added")
    def on_item_added(ev):
        from livekit.agents.llm import ChatMessage
        if not isinstance(ev.item, ChatMessage):
            return
        role = ev.item.role
        text = ev.item.text_content or ""
        if role == "user":
            logger.info(f"[USER] {text}")
        elif role == "assistant":
            logger.info(f"[AGENT] {text[:80]}...")

    # ── Session end — save report ──
    async def save_report():
        data = session.userdata
        report = {
            "room": ctx.room.name,
            "user": data.user_name,
            "topics_explored": data.preferred_topics,
            "articles_read": data.articles_read,
            "timestamp": datetime.now().isoformat()
        }
        fname = f"session_{ctx.room.name}_{datetime.now().strftime('%H%M%S')}.json"
        with open(fname, "w") as f:
            json.dump(report, f, indent=2)
        logger.info(f"Session saved → {fname}")

    ctx.add_shutdown_callback(save_report)

    await session.start(
        room=ctx.room,
        agent=TriageAgent(),
        room_input_options=RoomInputOptions(),
    )


if __name__ == "__main__":
    agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))