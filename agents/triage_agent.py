from livekit.agents import Agent, RunContext, function_tool
from livekit.agents.llm import ChatMessage
from dataclasses import dataclass, field


@dataclass
class NewsSession:
    user_name: str = ""
    preferred_topics: list = field(default_factory=list)
    articles_read: list = field(default_factory=list)
    last_search: str = ""


class TriageAgent(Agent):

    def __init__(self, **kwargs):
        super().__init__(
            instructions="""
            You are a friendly news assistant receptionist for Times of India.
            Your job:
            1. Greet the user warmly and ask their name
            2. Ask what kind of news they want:
               - Top headlines → transfer_to_headlines
               - Specific topic (sports, politics, tech, world, business) → transfer_to_topic
               - Full article detail → transfer_to_detail
               - News summary/brief → transfer_to_summary
            3. Route them to the correct specialist
            Keep it conversational and quick — this is voice.
            """,
            **kwargs
        )

    async def on_enter(self):
        await self.session.generate_reply(
            instructions="""
            Greet the user. Say you are their Times of India news assistant.
            Ask for their name and what kind of news they want today.
            Give them options: top headlines, specific topic, article detail, or daily summary.
            """
        )

    async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
        pass  # triage khud route karta hai, RAG nahi chahiye

    @function_tool()
    async def transfer_to_headlines(
        self,
        context: RunContext,
        user_name: str
    ):
        """Transfer to headline specialist for top news.
        Call when user wants top headlines or general news.

        Args:
            user_name: Name of the user.
        """
        self.session.userdata.user_name = user_name
        print(f"\n[TRIAGE] → HeadlineAgent | User: {user_name}")

        from agents.headline_agent import HeadlineAgent
        return HeadlineAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Transferring {user_name} to headlines"

    @function_tool()
    async def transfer_to_topic(
        self,
        context: RunContext,
        user_name: str,
        topic: str
    ):
        """Transfer to topic specialist for category-specific news.
        Call when user wants sports, politics, tech, world, or business news.

        Args:
            user_name: Name of the user.
            topic: The topic they are interested in.
        """
        self.session.userdata.user_name = user_name
        self.session.userdata.preferred_topics.append(topic)
        print(f"\n[TRIAGE] → TopicAgent | User: {user_name} | Topic: {topic}")

        from agents.topic_agent import TopicAgent
        return TopicAgent(
            topic=topic,
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Transferring {user_name} to {topic} news"

    @function_tool()
    async def transfer_to_detail(
        self,
        context: RunContext,
        user_name: str
    ):
        """Transfer to detail specialist for full article information.
        Call when user wants to know more about a specific article.

        Args:
            user_name: Name of the user.
        """
        self.session.userdata.user_name = user_name
        print(f"\n[TRIAGE] → DetailAgent | User: {user_name}")

        from agents.detail_agent import DetailAgent
        return DetailAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Transferring {user_name} to article detail"

    @function_tool()
    async def transfer_to_summary(
        self,
        context: RunContext,
        user_name: str
    ):
        """Transfer to summary agent for a daily news brief.
        Call when user wants a quick summary or digest of today's news.

        Args:
            user_name: Name of the user.
        """
        self.session.userdata.user_name = user_name
        print(f"\n[TRIAGE] → SummaryAgent | User: {user_name}")

        from agents.summary_agent import SummaryAgent
        return SummaryAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Transferring {user_name} to daily summary"