# Chat Agent - Modular Architecture

This directory contains the refactored chat agent implementation, split into modular sub-agents for better maintainability and extensibility.

## Architecture Overview

The chat agent has been refactored into the following components:

### Core Components

- **`ChatAgentOrchestrator`** - Main orchestrator that coordinates all sub-agents with conditional routing
- **`BaseAgent`** - Abstract base class for all sub-agents
- **`models.py`** - Shared data models and types

### Sub-Agents

1. **`PlannerAgent`** - Decides which prompt template to use based on context and user input
2. **`RerankerAgent`** - Handles document reranking for patient queries (only used for PATIENT chat type)
3. **`ExecutorAgent`** - Generates the final response using the selected prompt template

## File Structure

```
chat_agent/
├── __init__.py                 # Package exports and backward compatibility
├── chat_agent.py              # Backward compatibility wrapper
├── chat_agent_orchestrator.py # Main orchestrator with conditional routing
├── base_agent.py              # Base class for all agents
├── planner_agent.py           # Planning and template selection
├── reranker_agent.py          # Document reranking (PATIENT only)
├── executor_agent.py          # Response generation
├── models.py                  # Shared data models
└── README.md                  # This file
```

## Usage

### Basic Usage (Backward Compatible)

```python
from app.agents.chat_agent import ChatAgent

agent = ChatAgent()
result = await agent.process_chat(
    messages=messages,
    editor_state=editor_state,
    user_input=user_input,
    stream_id=stream_id,
    documents=documents
)
```

### Advanced Usage (Direct Sub-Agent Access)

```python
from app.agents.chat_agent import (
    ChatAgentOrchestrator,
    PlannerAgent,
    RerankerAgent,
    ExecutorAgent
)

# Use the orchestrator
orchestrator = ChatAgentOrchestrator()
result = await orchestrator.process_chat(...)

# Or use individual agents
planner = PlannerAgent()
reranker = RerankerAgent()
executor = ExecutorAgent()
```

## Workflow

The workflow uses conditional routing based on the chat type determined by the planner:

1. **Planner Agent**: Analyzes the context and user input to determine the appropriate chat type (CHAT, WEB, REPORT, PATIENT)

2. **Conditional Routing**: 
   - **For PATIENT queries with documents**: Planner → Reranker → Executor
   - **For all other queries**: Planner → Executor (skips reranker)

3. **Reranker Agent**: Only executed for PATIENT queries, reranks relevant documents based on the user's question

4. **Executor Agent**: Generates the final response using the selected prompt template and context

## Conditional Routing Logic

The orchestrator uses LangGraph's conditional edges to route the workflow:

```python
def _should_rerank(self, state: ChatAgentState) -> str:
    """Determine if reranking is needed based on chat type"""
    chat_type = state.get("chat_type")
    documents = state.get("documents")
    
    # Only rerank for PATIENT queries that have documents
    if chat_type == ChatType.PATIENT and documents:
        return "reranker"
    else:
        return "executor"
```

This ensures that:
- **PATIENT queries with documents** go through the full pipeline: Planner → Reranker → Executor
- **All other queries** skip reranking: Planner → Executor
- **PATIENT queries without documents** skip reranking: Planner → Executor

## Benefits of Modular Architecture

- **Maintainability**: Each agent has a single responsibility
- **Extensibility**: Easy to add new agents or modify existing ones
- **Testability**: Individual agents can be tested in isolation
- **Reusability**: Agents can be reused in different workflows
- **Debugging**: Easier to identify and fix issues in specific components
- **Efficiency**: Conditional routing avoids unnecessary processing

## Adding New Agents

To add a new sub-agent:

1. Create a new file (e.g., `new_agent.py`)
2. Inherit from `BaseAgent`
3. Implement the `execute` method
4. Add the agent to the orchestrator's workflow with appropriate conditional routing
5. Update the `__init__.py` exports if needed

Example:

```python
from app.agents.chat_agent.base_agent import BaseAgent

class NewAgent(BaseAgent):
    def __init__(self):
        super().__init__("new_agent")
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        # Your agent logic here
        return state
```

## State Management

All agents work with a shared state dictionary that contains:

- `messages`: List of chat messages
- `editor_state`: Current editor state
- `user_input`: User's input
- `chat_type`: Determined chat type
- `prompt_template`: Selected prompt template
- `prompt_args`: Arguments for the prompt template
- `response`: Generated response
- `error`: Any error messages
- `stream_id`: Stream identifier
- `documents`: Available documents

## Event Streaming

All agents use the `_send_event` method from `BaseAgent` to send streaming events to the frontend. This ensures consistent event formatting and error handling across all agents.

## Performance Considerations

- The conditional routing ensures that the reranker agent is only executed when necessary
- Non-PATIENT queries skip the potentially expensive document reranking step
- This improves performance for CHAT, WEB, and REPORT queries 