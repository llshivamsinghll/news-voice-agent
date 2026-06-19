from livekit.agents import Agent, RunContext, function_tool
from livekit.agents.llm import ChatMessage
from knowledge_base import search_by_category, search_by_keyword, format_articles


class TopicAgent(Agent):

    def __init__(self, topic: str = "general", **kwargs):
        self.topic = topic
        super().__init__(
            instructions=f"""
            You are a {topic} news specialist for Times of India.
            You have deep knowledge of {topic} related news today.
            Present news in a conversational way — this is voice.
            After sharing news, ask if they want detail on any story.
            If they ask about a different topic, transfer accordingly.
            """,
            **kwargs
        )

    async def on_enter(self):
        name = self.session.userdata.user_name

        # category se search karo
        results = search_by_category(self.topic)

        # nahi mila toh keyword se try karo
        if not results:
            results = search_by_keyword(self.topic)

        if results:
            context = format_articles(results)
        else:
            context = f"No {self.topic} news found today."

        await self.session.generate_reply(
            instructions=f"""
            Address {name}. Say you are the {self.topic} specialist.
            Share these {self.topic} news items naturally:
            {context}
            After sharing, ask if they want detail on any story.
            """
        )

    async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
        query = new_message.text_content

        # topic + keyword dono se search karo
        results = search_by_keyword(f"{self.topic} {query}")
        if not results:
            results = search_by_keyword(query)

        if results:
            context = format_articles(results)
            print(f"[TOPIC RAG:{self.topic}] ✅ {len(results)} articles mile")
            turn_ctx.add_message(
                role="assistant",
                content=f"[{self.topic.title()} News Context]:\n{context}"
            )
            await self.update_chat_ctx(turn_ctx)

    @function_tool()
    async def search_topic_news(self, context: RunContext, query: str) -> str:
        """Search for specific news within the current topic.

        Args:
            query: Search query within the topic.
        """
        results = search_by_keyword(f"{self.topic} {query}")
        return format_articles(results) if results else "No results found."

    @function_tool()
    async def transfer_to_different_topic(self, context: RunContext, new_topic: str):
        """Transfer to a different topic specialist.

        Args:
            new_topic: The new topic like sports, politics, tech, world, business.
        """
        self.session.userdata.preferred_topics.append(new_topic)
        print(f"[TOPIC] → TopicAgent({new_topic})")
        return TopicAgent(
            topic=new_topic,
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Switching to {new_topic} news"

    @function_tool()
    async def transfer_to_detail(self, context: RunContext, article_id: int):
        """Get full detail on a specific article.

        Args:
            article_id: The article ID to get detail for.
        """
        from agents.detail_agent import DetailAgent
        return DetailAgent(
            article_id=article_id,
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), f"Getting detail for article {article_id}"

    @function_tool()
    async def go_back_to_triage(self, context: RunContext):
        """Go back to main menu."""
        from agents.triage_agent import TriageAgent
        return TriageAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), "Going back to main menu"