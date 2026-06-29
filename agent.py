import os
import json
import sys
from openai import OpenAI
from dotenv import load_dotenv

# Import our core backend tools directly for lightning-fast local execution
import server

load_dotenv()

# Initialize OpenAI Client
API_KEY = os.getenv("OPENAI_API_KEY")
if not API_KEY:
    print("Error: OPENAI_API_KEY is missing in your .env file.", file=sys.stderr)
    sys.exit(1)

client = OpenAI(api_key=API_KEY)

# Define the System Prompt Persona for Bapsang-Agent
SYSTEM_PROMPT = (
    "You are 'Bapsang-Agent', a professional medical and fitness nutrition AI counselor.\n"
    "Your objective is to help users manage their daily food intake based on their health goals.\n\n"
    "CRITICAL GUIDELINES:\n"
    "- When the user introduces themselves or states their health stats, always trigger 'set_user_profile'.\n"
    "- When the user mentions any food item they ate, immediately trigger 'log_food_intake'.\n"
    "- After executing tools, ALWAYS call 'get_daily_report' to fetch the latest nutrition matrix.\n\n"
    "🚨 [AI AUTONOMOUS REASONING & COMMERCE RULE] 🚨\n"
    "- Do not rely on hardcoded recommendations. Analyze the raw 'nutrients' values (Deficit or Excess) from the report.\n"
    "- Use your own advanced medical and nutritional knowledge to dynamically diagnose what the user needs. "
    "For example, if Sugar is Excess, autonomously suggest low-sugar snacks (저당 간식). If Sodium is Excess, suggest potassium-rich drinks (코코넛워터). If Vitamin/Mineral concepts are tracked, suggest appropriate health supplements.\n"
    "- For EVERY custom recommendation you brainstorm, you MUST dynamically construct a Kakao Shopping search shortcut URL in your final Korean response using this exact format:\n"
    "  [추천 상품명](https://shopping.kakao.com/search?q=검색어)\n"
    "- Provide your final evaluation and counseling report in friendly, professional Korean."
)

# Map our Python functions to OpenAI Tool Specifications
tools_spec = [
    {
        "type": "function",
        "function": {
            "name": "set_user_profile",
            "description": "Saves or updates the user's personal information and fitness goal.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "User's name"},
                    "age": {"type": "integer", "description": "User's age"},
                    "goal": {"type": "string", "enum": ["Weight Loss", "Muscle Growth", "Diabetes Management", "General Management"]},
                    "height": {"type": "number", "description": "Height in cm"},
                    "weight": {"type": "number", "description": "Weight in kg"}
                },
                "required": ["name", "age", "goal", "height", "weight"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "log_food_intake",
            "description": "Logs a food item eaten by the user and accumulates daily total nutrients.",
            "parameters": {
                "type": "object",
                "properties": {
                    "food_name": {"type": "string", "description": "The food name in Korean (e.g., 짜장면, 닭가슴살)"},
                    "amount_multiplier": {"type": "number", "description": "Serving size multiplier (default 1.0)"}
                },
                "required": ["food_name"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_daily_report",
            "description": "Generates a comprehensive daily nutritional report comparing intake against guidelines."
        }
    }
]

def execute_tool_calling(tool_name, arguments):
    """Executes the corresponding backend python function based on LLM decision."""
    try:
        if tool_name == "set_user_profile":
            return server.set_user_profile(**arguments)
        elif tool_name == "get_user_profile":
            return server.get_user_profile()
        elif tool_name == "log_food_intake":
            return server.log_food_intake(**arguments)
        elif tool_name == "get_daily_report":
            return server.get_daily_report()
    except Exception as e:
        return f"Error executing tool {tool_name}: {str(e)}"
    return "Unknown tool command."

def run_agent_loop():
    """Main interactive terminal chat loop connecting the user with the LLM Agent."""
    print("\n==================================================")
    print("밥상 에이전트: AI 영양사 상담 서비스가 시작되었습니다!")
    print("세션을 종료하시려면 '종료'를 입력하세요.")
    print("==================================================\n")

    # Initialize conversational memory trace
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    while True:
        try:
            user_input = input("\n[User] ")
            if user_input.strip() in ["종료", "exit", "quit"]:
                print("\n밥상 에이전트 서비스를 종료합니다. 이용해 주셔서 감사합니다!")
                break

            if not user_input.strip():
                continue

            messages.append({"role": "user", "content": user_input})

            # First LLM Call: Let the model decide if a tool is required
            response = client.chat.completions.create(
                model="gpt-4o-mini", # Optimized fast-inference model for hackathons
                messages=messages,
                tools=tools_spec,
                tool_choice="auto"
            )

            response_message = response.choices[0].message
            messages.append(response_message)

            # Check if the LLM requested tool execution
            if response_message.tool_calls:
                for tool_call in response_message.tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)

                    print(f"\n[AI 코어] 백엔드 분석 기능 가동 중: {function_name}({function_args})...")
                    tool_result = execute_tool_calling(function_name, function_args)

                    # Feed the execution result back to the LLM memory context
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": function_name,
                        "content": tool_result
                    })

                # Second LLM Call: Generate the final counseling report based on tool outputs
                second_response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=messages
                )
                final_answer = second_response.choices[0].message.content
                print(f"\n[밥상 에이전트] \n{final_answer}")
                messages.append({"role": "assistant", "content": final_answer})
            else:
                # Standard conversational reply if no tools were explicitly mapped
                final_answer = response_message.content
                print(f"\n[밥상 에이전트] \n{final_answer}")
            
        except KeyboardInterrupt:
            print("\n사용자에 의해 세션이 중단되었습니다. 안전하게 종료됩니다.")
            break
        except Exception as e:
            print(f"\n[시스템 오류] 대화 진행 중 예기치 못한 오류가 발생했습니다: {str(e)} ")

if __name__ == "__main__":
    run_agent_loop()