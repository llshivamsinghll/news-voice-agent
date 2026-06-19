# Times of India News Agent - Multi-Agent Architecture

## Overview

This is a multi-agent voice assistant system that routes users through specialized news agents based on their interests. Built with LiveKit Agents framework, it uses hierarchical agent handoff to provide conversational news delivery.

---

## Agent Hierarchy & Handoff Mechanism

### 1. TriageAgent (Entry Point)
**Role**: Receptionist - Greets user and determines routing path

**Responsibilities**:
- Greet user warmly and collect name
- Ask what type of news content they want
- Route to appropriate specialist agent

**Handoff Transfer Methods**:
```python
transfer_to_headlines(user_name: str)
transfer_to_topic(user_name: str, topic: str)
transfer_to_detail(user_name: str)
transfer_to_summary(user_name: str)
```

**Context Transfer**: Returns new agent instance with copied chat context:
```python
HeadlineAgent(chat_ctx=self.chat_ctx.copy(exclude_instructions=True))
```

---

### 2. Specialist Agents

#### HeadlineAgent
- **Purpose**: Present top 5 headlines and handle headline-specific queries
- **Entry Behavior**: Automatically fetches and presents top headlines on session start
- **RAG Integration**: Searches knowledge base when user asks follow-up questions
- **Can Transfer To**: TopicAgent (topic-specific), DetailAgent (full article)

#### TopicAgent
- **Purpose**: Deliver category-specific news (sports, politics, tech, world, business)
- **Initialization Parameter**: `topic: str`
- **Entry Behavior**: Searches by category first, then keyword fallback
- **RAG Integration**: Dual search - topic+keyword combined, then keyword-only fallback
- **Can Transfer To**: DetailAgent (article details), other TopicAgent (different topic)

#### DetailAgent
- **Purpose**: Provide in-depth article information
- **Initialization Parameter**: `article_id: int` (optional)
- **Entry Behavior**: If article_id provided, displays article details; else asks for keyword
- **Session Tracking**: Records `articles_read` list on every detail view
- **RAG Integration**: Keyword-based article search

#### SummaryAgent (Multi-Step Workflow)
- **Purpose**: Sequential delivery of daily news brief
- **Structure**: Step-based pipeline instead of free-form conversation
- **Workflow Steps**:
  1. `SummaryStep1_Headlines` - Top 3 headlines
  2. `SummaryStep2_Sports` - Sports updates
  3. `SummaryStep3_FinalPicks` - Curated selections

**Handoff Pattern**: Each step transfers to next step via `next_step()` function tool

---

## Session Management & Context Preservation

### NewsSession Dataclass
Persistent state maintained across all agent transfers:

```python
@dataclass
class NewsSession:
    user_name: str              # Set by TriageAgent
    preferred_topics: list      # Appended by TopicAgent
    articles_read: list         # Appended by DetailAgent
    last_search: str            # Set by DetailAgent
```

**Why It Matters**: When agents transfer, the new agent inherits the same session object, allowing access to previous interactions and user preferences.

---

## Pipeline Architecture

### Data Flow Diagram
```
User Voice Input
       ↓
[Speech-to-Text: Deepgram STT]
       ↓
[LLM Processing: Groq LLaMA 3.3-70B]
       ↓
    TriageAgent (Route Decision)
       ↓
    ┌─────────────────────────────────┐
    ↓           ↓           ↓          ↓
HeadlineAgent TopicAgent DetailAgent SummaryAgent
    ↓           ↓           ↓          ↓
[RAG Knowledge Base Search]
    ↓
[LLM Generates Response]
    ↓
[Text-to-Speech: Deepgram TTS]
    ↓
User Voice Output
```

### Component Interactions

**1. Speech-to-Text (STT)**
- Service: Deepgram
- Converts user voice → text transcript
- Logged as `[USER]` messages in conversation history

**2. LLM Processing**
- Service: Groq (LLaMA 3.3-70B)
- Receives: Instructions + chat history + RAG context
- Outputs: Next response or function tool call

**3. RAG (Retrieval Augmented Generation)**
- **Knowledge Source**: `news_data.json` (populated by scraper.py)
- **Search Methods**:
  - `search_by_keyword(query)` - Scoring-based text matching
  - `search_by_category(category)` - Exact category filter
  - `get_article_by_id(article_id)` - Direct lookup
- **Context Injection**: Results formatted and added to chat context
- **RAG Log Format**: `[HEADLINE RAG] ✅ 5 articles mile`

**4. Function Tools**
- Agent-specific tools invoked by LLM when needed
- Example: `transfer_to_topic(topic="sports")` - LLM decides when to call this
- Tools are added to LLM instructions, LLM chooses which to call

**5. Text-to-Speech (TTS)**
- Service: Deepgram (Aura Asteria EN)
- Converts agent response → voice output
- Logged as `[AGENT]` messages in conversation history

---

## Handoff Mechanism: How .end Works

### Session End Flow

```python
# In agent.py entrypoint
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
```

### What Triggers Session End
- User disconnects from room
- Room/session times out
- Shutdown signal received

### Report Output Example
```json
{
  "room": "news_room_1",
  "user": "Raj",
  "topics_explored": ["sports", "politics"],
  "articles_read": [1, 3, 7],
  "timestamp": "2025-06-19T14:30:45.123456"
}
```

### .end Semantics
- `.end` represents the terminal state of a conversation session
- Session data (userdata) is serialized to JSON file
- File naming: `session_{room_name}_{timestamp}.json`
- Report location: Project root directory
- Contains: Full interaction history snapshot

---

## Workflow Architecture

### Request-Response Cycle Per Agent

```
Agent Receives Message
       ↓
1. on_user_turn_completed() triggered
       ↓
2. RAG Search (if implemented)
       - Query knowledge base
       - Format results
       - Add to chat context
       ↓
3. LLM Inference
       - Receives: System instructions + chat history + RAG context
       - Generates: Response or function tool call
       ↓
4. Two Possible Outcomes:
       ├─ Normal Response → TTS → User hears output
       └─ Function Tool Call → Handoff to new agent
              ↓
              New Agent's on_enter() called
              Chat context transferred
              Cycle repeats
```

### Agent Transfer Handoff Pattern

**Step 1: Function Tool Declaration**
```python
@function_tool()
async def transfer_to_detail(self, context: RunContext, article_id: int):
    """Transfer to detail agent when user wants full article info."""
    return DetailAgent(
        article_id=article_id,
        chat_ctx=self.chat_ctx.copy(exclude_instructions=True)
    ), f"Transferring to article {article_id}"
```

**Step 2: LLM Invokes Tool**
- LLM analyzes user intent
- If tool is relevant, LLM calls it
- Tool returns: (new_agent_instance, description_message)

**Step 3: Context Copy**
```python
self.chat_ctx.copy(exclude_instructions=True)
```
- Copies chat history (all messages)
- Excludes old agent's instructions (new agent has own)
- New agent receives fresh session object (same userdata)

**Step 4: New Agent Initialization**
```python
async def on_enter(self):
    # Called when new agent takes over
    # Access: self.session.userdata (persists from previous agent)
```

---

## Workflow Examples

### Scenario 1: Headlines → Topic → Detail

```
User: "I want news"
        ↓
    TriageAgent processes → asks for name and preference
        ↓
User: "I'm Raj, give me sports news"
        ↓
    TriageAgent → transfer_to_topic("sports")
        ↓
    TopicAgent (sports) starts, gets user_name="Raj" from session
        ↓
    on_enter() fetches sports articles via search_by_category("sports")
        ↓
    RAG context added: formatted article list
        ↓
User: "Tell me about the cricket match"
        ↓
    TopicAgent → on_user_turn_completed() triggered
        ↓
    RAG search: search_by_keyword("sports cricket match")
        ↓
    Results formatted and added to chat context
        ↓
    LLM generates response with context
        ↓
User: "I want full details"
        ↓
    LLM calls: transfer_to_detail(article_id=3)
        ↓
    DetailAgent starts with article_id=3, articles_read=[3] recorded
```

### Scenario 2: Summary Workflow (Multi-Step)

```
User: "Give me daily brief"
        ↓
    TriageAgent → transfer_to_summary()
        ↓
    SummaryStep1_Headlines on_enter()
        → Presents 3 top headlines
        → Prompts: "Ready for Step 2?"
        ↓
User: "Yes"
        ↓
    LLM calls: next_step()
        ↓
    SummaryStep2_Sports on_enter()
        → Searches category: "sports"
        → Presents sports news
        → Prompts: "Ready for Step 3?"
        ↓
User: "Yes"
        ↓
    LLM calls: next_step()
        ↓
    SummaryStep3_FinalPicks on_enter()
        → Curated selections
        ↓
User disconnects
        ↓
    save_report() called in shutdown callback
        → Session JSON saved
```

---

## Key Implementation Details

### Session Userdata Preservation
- Each agent constructor accepts `**kwargs` to parent Agent class
- Session object passed via: `self.session.userdata`
- Modification in one agent = visible in all subsequent agents
- Example:
  ```python
  # In TriageAgent
  self.session.userdata.user_name = user_name  # Set
  
  # In HeadlineAgent (later)
  name = self.session.userdata.user_name  # Retrieved
  ```

### RAG Context Injection Pattern
```python
async def on_user_turn_completed(self, turn_ctx, new_message: ChatMessage):
    query = new_message.text_content
    results = search_by_keyword(query)
    if results:
        context = format_articles(results)
        turn_ctx.add_message(
            role="assistant",
            content=f"[Context]:\n{context}"
        )
        await self.update_chat_ctx(turn_ctx)
```

### Function Tool Pattern
- Declared with `@function_tool()` decorator
- Must have `context: RunContext` parameter
- Return type: `(Agent, str)` for handoff or `str` for normal response
- LLM decides which tool to invoke based on instructions

### Instructions Copying
```python
self.chat_ctx.copy(exclude_instructions=True)
```
- Preserves: Message history, chat state
- Excludes: Previous agent's system instructions
- Each agent defines own instructions in `super().__init__(instructions=...)`

---

## Technology Stack

- **Orchestration**: LiveKit Agents 1.6
- **Speech**: Deepgram STT/TTS
- **LLM**: Groq (LLaMA 3.3-70B)
- **VAD**: Silero
- **Data**: JSON-based knowledge base
- **Scraping**: BeautifulSoup 4.12

---

## Conclusion

The Times of India News Agent implements a sophisticated multi-agent handoff system where:
1. **TriageAgent** routes incoming requests
2. **Specialist agents** handle specific content types with RAG-enhanced context
3. **Session state** persists across all transfers
4. **Context copying** enables clean transitions without information loss
5. **Function tools** allow LLM-driven decision-making for transfers
6. **Pipeline architecture** integrates voice I/O, LLM reasoning, and knowledge retrieval
7. **.end behavior** captures session history for analytics
