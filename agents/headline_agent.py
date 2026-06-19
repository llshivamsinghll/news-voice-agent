from livekit.agents import Agent, RunContext, function_tool
from livekit.agents.llm import ChatMessage
from knowledge_base import get_top_headlines, search_by_keyword, format_articles


class HeadlineAgent(Agent):

    def __init__(self, **kwargs):
        super().__init__(
            instructions="""
            You are a headline news specialist for Times of India.
            You present today's top headlines clearly and concisely.
            After sharing headlines, ask if they want more detail on any story.
            If they want topic-specific news, transfer to topic specialist.
            Keep responses short — this is voice.
            """,
            **kwargs
        )

    async def on_enter(self):
        name = self.session.userdata.user_name
        headlines = get_top_headlines(5)
        await self.session.generate_reply(
            instructions=f"""
            Address {name}. Say you are the headline specialist.
            Read these top 5 headlines naturally:
            {headlines}
            After reading, ask if they want detail on any of these stories.
            """
        )

    async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
        query = new_message.text_content
        results = search_by_keyword(query)
        if results:
            context = format_articles(results)
            print(f"[HEADLINE RAG] ✅ {len(results)} articles mile")
            turn_ctx.add_message(
                role="assistant",
                content=f"[Relevant Headlines]:\n{context}"
            )
            await self.update_chat_ctx(turn_ctx)

    @function_tool()
    async def get_more_headlines(self, context: RunContext, count: int = 10) -> str:
        """Get more headlines beyond the initial 5.

        Args:
            count: Number of headlines to fetch.
        """
        return get_top_headlines(count)

    @function_tool()
    async def transfer_to_topic(self, context: RunContext, topic: str):
        """Transfer to topic specialist when user asks for category news.

        Args:
            topic: The topic like sports, politics, tech.
        """
        print(f"[HEADLINE] → TopicAgent | Topic: {topic}")
        from agents.topic_agent import TopicAgent
        return TopicAgent(
            topic=topic,
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Transferring to {topic} news"

    @function_tool()
    async def transfer_to_detail(self, context: RunContext, article_id: int):
        """Transfer to detail agent when user wants full article info.

        Args:
            article_id: The ID of the article from headlines.
        """
        self.session.userdata.last_search = str(article_id)
        print(f"[HEADLINE] → DetailAgent | Article: {article_id}")
        from agents.detail_agent import DetailAgent
        return DetailAgent(
            article_id=article_id,
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Getting detail for article {article_id}"

    @function_tool()
    async def go_back_to_triage(self, context: RunContext):
        """Go back to main menu when user wants to change what they need."""
        from agents.triage_agent import TriageAgent
        return TriageAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), "Going back to main menu"