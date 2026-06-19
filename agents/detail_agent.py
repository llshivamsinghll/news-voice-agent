from livekit.agents import Agent, RunContext, function_tool
from livekit.agents.llm import ChatMessage
from knowledge_base import get_article_by_id, search_by_keyword, format_articles


class DetailAgent(Agent):

    def __init__(self, article_id: int = None, **kwargs):
        self.article_id = article_id
        super().__init__(
            instructions="""
            You are an article detail specialist for Times of India.
            You give in-depth information about specific news articles.
            Explain the article clearly and answer follow-up questions.
            Keep voice responses concise — offer to elaborate if needed.
            """,
            **kwargs
        )

    async def on_enter(self):
        name = self.session.userdata.user_name

        if self.article_id:
            article = get_article_by_id(self.article_id)
            if article:
                detail = f"Title: {article['title']}\nCategory: {article['category']}\nURL: {article['url']}"
                self.session.userdata.articles_read.append(self.article_id)
                await self.session.generate_reply(
                    instructions=f"""
                    Address {name}. Present this article detail naturally:
                    {detail}
                    Ask if they have questions about this article or want to explore something else.
                    """
                )
                return

        await self.session.generate_reply(
            instructions=f"""
            Address {name}. Ask which article they want detail on.
            Tell them to mention a keyword or topic from the headlines they heard.
            """
        )

    async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
        query = new_message.text_content
        results = search_by_keyword(query)

        if results:
            context = format_articles(results)
            print(f"[DETAIL RAG] ✅ {len(results)} articles mile")
            turn_ctx.add_message(
                role="assistant",
                content=f"[Article Detail Context]:\n{context}"
            )
            await self.update_chat_ctx(turn_ctx)

    @function_tool()
    async def find_article(self, context: RunContext, keyword: str) -> str:
        """Search for an article by keyword to get its detail.

        Args:
            keyword: Keyword from the article title.
        """
        results = search_by_keyword(keyword)
        if results:
            self.session.userdata.articles_read.append(results[0]["id"])
            return format_articles(results[:3])
        return "Article nahi mila. Koi aur keyword try karo."

    @function_tool()
    async def transfer_to_headlines(self, context: RunContext):
        """Go back to headlines when user wants to see more news."""
        from agents.headline_agent import HeadlineAgent
        return HeadlineAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), "Going back to headlines"

    @function_tool()
    async def go_back_to_triage(self, context: RunContext):
        """Go back to main menu."""
        from agents.triage_agent import TriageAgent
        return TriageAgent(
            chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
        ), "Going back to main menu"