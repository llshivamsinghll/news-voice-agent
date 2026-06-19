from livekit.agents import Agent, RunContext, function_tool
from livekit.agents.llm import ChatMessage
from knowledge_base import get_top_headlines, search_by_category, format_articles


# ─── Workflow steps ───────────────────────────────────────────


class SummaryStep1_Headlines(Agent):
    """Step 1 — Top headlines sunao"""

    def __init__(self, **kwargs):
        super().__init__(
            instructions="You are presenting step 1 of the daily news brief — top headlines.",
            **kwargs
        )

    async def on_enter(self):
        name = self.session.userdata.user_name
        headlines = get_top_headlines(3)
        await self.session.generate_reply(
            instructions=f"""
            Tell {name} this is Step 1 of their daily brief — Top Headlines.
            Read these 3 headlines:
            {headlines}
            Then say: Moving to Step 2 — Sports update. Ready?
            """
        )

    @function_tool()
    async def next_step(self, context: RunContext):
        """Move to next step when user is ready."""
        return SummaryStep2_Sports(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), "Moving to sports"


class SummaryStep2_Sports(Agent):
    """Step 2 — Sports news sunao"""

    def __init__(self, **kwargs):
        super().__init__(
            instructions="You are presenting step 2 of the daily news brief — sports.",
            **kwargs
        )

    async def on_enter(self):
        name = self.session.userdata.user_name
        sports = search_by_category("sports")
        context = format_articles(sports) if sports else "No sports news today."
        await self.session.generate_reply(
            instructions=f"""
            Tell {name} this is Step 2 — Sports Update.
            Share this sports news:
            {context}
            Then say: Moving to Step 3 — Final picks. Ready?
            """
        )

    @function_tool()
    async def next_step(self, context: RunContext):
        """Move to next step when user is ready."""
        return SummaryStep3_Final(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), "Moving to final picks"


class SummaryStep3_Final(Agent):
    """Step 3 — Editor's picks / wrap up"""

    def __init__(self, **kwargs):
        super().__init__(
            instructions="You are presenting step 3 of the daily brief — editor's picks and wrap up.",
            **kwargs
        )

    async def on_enter(self):
        name = self.session.userdata.user_name
        world = search_by_category("world")
        context = format_articles(world) if world else get_top_headlines(3)
        await self.session.generate_reply(
            instructions=f"""
            Tell {name} this is Step 3 — Editor's Picks and wrap up.
            Share these highlights:
            {context}
            Wrap up the daily brief. Ask if they want to explore any topic further.
            """
        )

    @function_tool()
    async def explore_topic(self, context: RunContext, topic: str):
        """Transfer to topic agent if user wants to explore further.

        Args:
            topic: Topic to explore.
        """
        from agents.topic_agent import TopicAgent
        return TopicAgent(
            topic=topic,
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Exploring {topic}"

    @function_tool()
    async def go_back_to_triage(self, context: RunContext):
        """Go back to main menu."""
        from agents.triage_agent import TriageAgent
        return TriageAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), "Back to main menu"


# ─── Entry point for summary ──────────────────────────────────

class SummaryAgent(Agent):
    """Entry — workflow shuru karo"""

    def __init__(self, **kwargs):
        super().__init__(
            instructions="Start the daily news brief workflow.",
            **kwargs
        )

    async def on_enter(self):
        # seedha Step 1 pe jaao
        await self.session.update_agent(
            SummaryStep1_Headlines(
                chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
            )
        )