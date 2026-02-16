import anthropic
import requests
import streamlit as st

# Page config
st.set_page_config(page_title="AI Agent Chat", page_icon="🤖")
st.title("🤖 AI Agent Chat")
st.caption("Powered by Claude with Weather, News, and Calculator tools")

# Get API keys from Streamlit secrets
client = anthropic.Anthropic(api_key=st.secrets["ANTHROPIC_API_KEY"])

# Tool definitions
tools = [
    {
        "name": "calculator",
        "description": "A simple calculator that can add, subtract, multiply, or divide two numbers.",
        "input_schema": {
            "type": "object",
            "properties": {
                "operation": {"type": "string", "enum": ["add", "subtract", "multiply", "divide"]},
                "num1": {"type": "number"},
                "num2": {"type": "number"}
            },
            "required": ["operation", "num1", "num2"]
        }
    },
    {
        "name": "get_weather",
        "description": "Get the current real-time weather for any location in the world.",
        "input_schema": {
            "type": "object",
            "properties": {
                "location": {"type": "string", "description": "City name"}
            },
            "required": ["location"]
        }
    },
    {
        "name": "get_news",
        "description": "Get the latest news headlines.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search term for news"},
                "country": {"type": "string", "enum": ["us", "gb", "ca", "au", "jp", "fr", "de", "in"]}
            },
            "required": []
        }
    }
]

# Tool functions
def calculator(operation, num1, num2):
    if operation == "add": return num1 + num2
    elif operation == "subtract": return num1 - num2
    elif operation == "multiply": return num1 * num2
    elif operation == "divide": return num1 / num2

def get_weather(location):
    api_key = st.secrets["OPENWEATHER_API_KEY"]
    params = {"q": location, "appid": api_key, "units": "metric"}
    try:
        response = requests.get("http://api.openweathermap.org/data/2.5/weather", params=params)
        response.raise_for_status()
        data = response.json()
        temp = data["main"]["temp"]
        feels_like = data["main"]["feels_like"]
        description = data["weather"][0]["description"]
        humidity = data["main"]["humidity"]
        return f"{description.capitalize()}, {temp}°C (feels like {feels_like}°C), humidity {humidity}%"
    except Exception as e:
        return f"Error: {str(e)}"

def get_news(query=None, country="us"):
    api_key = st.secrets["NEWS_API_KEY"]
    if query:
        url = "https://newsapi.org/v2/everything"
        params = {"q": query, "apiKey": api_key, "language": "en", "sortBy": "publishedAt", "pageSize": 5}
    else:
        url = "https://newsapi.org/v2/top-headlines"
        params = {"country": country, "apiKey": api_key, "pageSize": 5}
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        articles = response.json().get("articles", [])
        if not articles:
            return "No news found."
        news_summary = []
        for i, article in enumerate(articles[:5], 1):
            title = article.get("title", "No title")
            source = article.get("source", {}).get("name", "Unknown")
            description = article.get("description", "")
            news_summary.append(f"{i}. {title} ({source})\n   {description[:100]}...")
        return "\n\n".join(news_summary)
    except Exception as e:
        return f"Error: {str(e)}"

def process_message(user_message, conversation_history):
    conversation_history.append({"role": "user", "content": user_message})
    
    while True:
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            tools=tools,
            messages=conversation_history
        )
        
        if message.stop_reason == "tool_use":
            tool_results = []
            for block in message.content:
                if block.type == "tool_use":
                    if block.name == "calculator":
                        result = calculator(block.input["operation"], block.input["num1"], block.input["num2"])
                    elif block.name == "get_weather":
                        result = get_weather(block.input["location"])
                    elif block.name == "get_news":
                        result = get_news(block.input.get("query"), block.input.get("country", "us"))
                    else:
                        result = "Unknown tool"
                    tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(result)})
            
            conversation_history.append({"role": "assistant", "content": message.content})
            conversation_history.append({"role": "user", "content": tool_results})
            
        elif message.stop_reason == "end_turn":
            final_text = ""
            for block in message.content:
                if block.type == "text":
                    final_text = block.text
                    break
            conversation_history.append({"role": "assistant", "content": message.content})
            return final_text
        else:
            response_text = ""
            for block in message.content:
                if block.type == "text":
                    response_text = block.text
                    break
            conversation_history.append({"role": "assistant", "content": message.content})
            return response_text

# Initialize chat history
if "messages" not in st.session_state:
    st.session_state.messages = []
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []

# Display chat messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Ask me anything! I can check weather, find news, or do calculations."):
    # Display user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)
    
    # Get agent response
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = process_message(prompt, st.session_state.conversation_history)
            st.markdown(response)
    
    # Add assistant response to chat history
    st.session_state.messages.append({"role": "assistant", "content": response})
