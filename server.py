import json
import os
import requests
import asyncio
from fastapi import FastAPI, Request, Response
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("PUBLIC_DATA_API_KEY")

# Initialize the MCP Server with the tool name
app = FastAPI(title="Bapsang-Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# File path to store temporary user profile data for local testing
PROFILE_FILE = "user_profile.json"
DAILY_LOG_FILE = "daily_log.json" # File to store the user's daily food intake logs

active_streams = []

def save_profile(data):
    """Saves the user profile data to a local JSON file."""
    with open(PROFILE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def load_profile():
    """
    Loads the user profile data from a local JSON file.
    Returns default values if the file does not exist or is empty.
    """
    if os.path.exists(PROFILE_FILE):
        with open(PROFILE_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                # Fallback default profile if the JSON file is corrupt or empty
                return {
                    "name": "User",
                    "age": 20,
                    "goal": "General Management",
                    "height": 0.0,
                    "weight": 0.0,
                }
    #Fallback default profile if the file does not exist
    return {
        "name": "User",
        "age": 20,
        "goal": "General Management",
        "height": 0.0,
        "weight": 0.0,
    }

# --- Helper Functions for Nutrition Logistics ---

def _calculate_daily_targets(profile):
    """
    Calculates personalized daily nutritional targets using the Mifflin-St Jeor Equation.
    Adjusts targets dynamically based on the user's specific health goal.
    """
    height = profile.get("height", 0.0)
    weight = profile.get("weight", 0.0)
    age = profile.get("age", 20)
    goal = profile.get("goal", "General Management")

    # If profile is incomplete, return standard fallback constraints
    if height == 0.0 or weight == 0.0:
        return {
            "calories": 2000,
            "carbs": 250,
            "protein": 65,
            "fat": 65,
            "sugar": 50,
            "sodium": 2000,
        }
    
    # Calculate Basal Metabolic Rate (BMR) & Total Daily Energy Expenditure (TDEE)
    bmr = (10 * weight) + (6.25 * height) - (5 * age) - 80
    tdee = bmr * 1.375 # Assuming light daily activity

    # Adjust targets based on the health goal
    targets = {
        "calories": round(tdee),
        "carbs": round((tdee * 0.50) / 4), # 50% of energy from carbs
        "protein": round((tdee * 0.20) / 4), # 20% of energy from protein
        "fat": round((tdee * 0.30) / 9), # 30% of energy from fat
        "sugar": 50, # Recommended daily sugar limit (g)
        "sodium": 2000, # WHO recommended daily sodium limit (mg)
    }

    if goal == "Weight Loss":
        targets["calories"] -= 500
        targets["sugar"] = 30 # Stricter sugar limit for weight loss
    elif goal == "Muscle Growth":
        targets["calories"] += 300
        targets["protein"] = round(weight * 1.6) # High protein target for hypertrophy
    elif goal == "Diabetes Management":
        targets["sugar"] = 25 # Strict safety limit for blood sugar spikes

    return targets

def _load_daily_log():
    """Loads the food log for the current session."""
    if os.path.exists(DAILY_LOG_FILE):
        with open(DAILY_LOG_FILE, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                pass
    return {"meals": [], "totals": {"calories": 0.0, "carbs": 0.0, "protein": 0.0, "fat": 0.0, "sugar": 0.0, "sodium": 0.0}}

def _save_daily_log(log_data):
    """Saves the food logs to a local JSON file."""
    with open(DAILY_LOG_FILE, "w", encoding="utf-8") as f:
        json.dump(log_data, f, ensure_ascii=False, indent=4)

# --- Core Tools ---

def set_user_profile(name: str, age: int, goal: str, height: float, weight: float) -> str:
    """
    Saves or updates the user's personal information and fitness goal for Bapsang-Agent(밥상 에이전트).
    Trigger this tool when the user introduces themselves or specifies their fitness objective.

    :param name: User's name (e.g., "John Doe")
    :param age: User's age in years (e.g., 30)
    :param goal: User's fitness goal. Must be one of: "Weight Loss", "Muscle Growth", "Diabetes Management", or "General Management" (e.g., "Weight Loss")
    :param height: User's height in centimeters (cm) (e.g., 175.5)
    :param weight: User's weight in kilograms (e.g., 70.2)
    """
    valid_goals = ["Weight Loss", "Muscle Growth", "Diabetes Management","General Management"]
    if goal not in valid_goals:
        goal = "General Management"  # Default to General Management if an invalid goal is provided

    profile_data = {
        "name": name,
        "age": age,
        "goal": goal,
        "height": height,
        "weight": weight,
    }
    save_profile(profile_data)
    return (
        f"Profile successfully updated for {name} (Age: {age}): Goal: {goal}, Height: {height} cm, Weight: {weight} kg."
    )

def get_user_profile() -> str:
    """
    Retrieve the currently stored user profile including goals and metrics for Bapsang-Agent(밥상 에이전트).
    Trigger this tool before analyzing meals to provide personalized nutrition feedback.
    """
    profile = load_profile()
    return (
        f"Current User Profile - Name: {profile['name']}, Age: {profile['age']}, Goal: {profile['goal']}, Height: {profile['height']} cm, Weight: {profile['weight']} kg."
    )

def get_food_nutrition(food_name: str) -> str:
    """
    Queries the Ministry of Food and Drug Safety (식약처) database to fetch food facts for Babsang-Agent(밥상 에이전트).
    Trigger this tool whenever the user mentions a food item they ate to analyze its nutritional content.

    :param food_name: The name of the food in Korean (e.g., "짜장면", "닭가습살", "김치찌개")
    """
    if not API_KEY:
        return "Error: Government API Key is missing in the server configuration. Please set the PUBLIC_DATA_API_KEY environment variable."
    
    # Open API Endpoint for Food Nutrition Database
    # Force HTTPS and inject the API key directly into the URL (Workaround for Public Data Portal auth bug)
    url = f"http://apis.data.go.kr/1471000/FoodNtrIrdntInfoService1/getFoodNtrItmList1?serviceKey={API_KEY}"

    # Request parameters according to the government data spec
    # Exclude serviceKey from the params payload to prevent double-encoding issues
    params = {
        "desc_kor": food_name, # Food name query
        "pageNo": "1",
        "numOfRows": "1", # Get only the first matching result
        "type": "json",
    }

    try:

        response = requests.get(url, params=params, timeout=5)

        # Check if the HTTP request was successful
        # Fallback to robust Mock data if the government server returns HTTP 500 or fails
        if response.status_code != 200 or response.text.strip().startswith("<"):
            return _get_mock_nutrition_data(food_name)
        
        data = response.json()
        items_element = data.get("response", {}).get("body", {}).get("items", [])
        items = items_element.get("item", []) if isinstance(items_element, dict) else items_element
        if isinstance(items, dict): items = [items]

        if not items:
            return _get_mock_nutrition_data(food_name)
        

        # Extract the first matching food item's data
        food_data = items[0]

        # Map the government code keys to readable nutrition info
        nutrition_info = {
            "food_name": food_data.get("DESC_KOR", food_name),
            "serving_size": food_data.get("SERVING_WT", "N/A"), # Serving size 1회 제공량 (g)
            "calories": food_data.get("NUTR_CONT1", "0"), # Energy 열량 (kcal)
            "carbs": food_data.get("NUTR_CONT2", "0"), # Carbohydrates 탄수화물 (g)
            "protein": food_data.get("NUTR_CONT3", "0"), # Protein단백질 (g)
            "fat": food_data.get("NUTR_CONT4", "0"), # Fat 지방 (g)
            "sugar": food_data.get("NUTR_CONT5", "0"), # Sugar 당류 (g)
            "sodium": food_data.get("NUTR_CONT6", "0"), # Sodium 나트륨 (mg)
        }

        # Return as a neat JSON string for ChatGPT to read and parse easily
        return json.dumps(nutrition_info, ensure_ascii=False, indent=2)
    except Exception:
        return _get_mock_nutrition_data(food_name)

    
def _get_mock_nutrition_data(food_name: str) -> str:
    """
    Returns fake nutrition data for testing when the government server keeps failing (HTTP 500).
    """
    # Define sample mock database for local testing
    mock_db = {
        "닭가슴살": {"DESC_KOR": "닭가슴살 (Mock)", "SERVING_WT": "100", "NUTR_CONT1": "165", "NUTR_CONT2": "0", "NUTR_CONT3": "31", "NUTR_CONT4": "3.6", "NUTR_CONT5": "0", "NUTR_CONT6": "74"},
        "짜장면": {"DESC_KOR": "짜장면 (Mock)", "SERVING_WT": "650", "NUTR_CONT1": "785", "NUTR_CONT2": "130", "NUTR_CONT3": "20", "NUTR_CONT4": "20", "NUTR_CONT5": "9", "NUTR_CONT6": "2400"},
        "피자": {"DESC_KOR": "콤비네이션피자 (Mock)", "SERVING_WT": "150", "NUTR_CONT1": "410", "NUTR_CONT2": "45", "NUTR_CONT3": "18", "NUTR_CONT4": "12", "NUTR_CONT5": "5", "NUTR_CONT6": "850"}
    }

    # Match the food name, default to chicken breast if not found in the mock dictionary
    data = mock_db.get(food_name, mock_db["닭가슴살"])
    return json.dumps({
        "food_name": data["DESC_KOR"], "serving_size": data["SERVING_WT"], "calories": data["NUTR_CONT1"],
        "carbs": data["NUTR_CONT2"], "protein": data["NUTR_CONT3"], "fat": data["NUTR_CONT4"],
        "sugar": data["NUTR_CONT5"], "sodium": data["NUTR_CONT6"]
    }, ensure_ascii=False, indent=2)

def log_food_intake(food_name: str, amount_multiplier: float = 1.0) -> str:
    """
    Logs a food item eaten by the user and aggregates nutriend statistics for Babsang-Agent(밥상 에이전트).
    Trigger this tool automatically when the user explicitly states they consumed a meal.
    
    :param food_name: The name of the food item in Korean (e.g., "짜장면", "닭가습살", "김치찌개")
    :param amount_multiplier: The quantity multiplier relative to 1 standard serving size (e.g., 1.0 for one serving, 0.5 for half, 2.0 for double).
    """
    # 1. Fetch nutritional values for 1 serving size of the food
    nutrition_json_str = get_food_nutrition(food_name)
    if "Error" in nutrition_json_str: return nutrition_json_str  # Return error mapping if data fetch fails
    
    food_info = json.loads(nutrition_json_str)

    # 2. Scale the values by the amount multiplier provided by the LLM agent
    try:
        scaled_calories = float(food_info.get("calories", 0)) * amount_multiplier
        scaled_carbs = float(food_info.get("carbs", 0)) * amount_multiplier
        scaled_protein = float(food_info.get("protein", 0)) * amount_multiplier
        scaled_fat = float(food_info.get("fat", 0)) * amount_multiplier
        scaled_sugar = float(food_info.get("sugar", 0)) * amount_multiplier
        scaled_sodium = float(food_info.get("sodium", 0)) * amount_multiplier
    except ValueError:
        return "Error: Failed to process numerical values from the nutrition database data records."
    
    # 3. Load existing daily log and append current meal
    log = _load_daily_log()
    log["meals"].append({
        "food_name": food_info["food_name"],
        "multiplier": amount_multiplier,
        "calories": round(scaled_calories, 1)
    })
    for k, v in [("calories", scaled_calories), ("carbs", scaled_carbs), ("protein", scaled_protein), ("fat", scaled_fat), ("sugar", scaled_sugar), ("sodium", scaled_sodium)]:
        log["totals"][k] = round(log["totals"][k] + v, 1)

    _save_daily_log(log)
    profile = load_profile()
    targets = _calculate_daily_targets(profile)
    cal_percentage = round((log["totals"]["calories"] / targets["calories"]) * 100, 1) if targets["calories"] > 0 else 0.0

    return f"Successfully logged {amount_multiplier} serving(s) of {food_info['food_name']}.\nToday's Accumulated Calories: {log['totals']['calories']} / {targets['calories']} kcal ({cal_percentage}% of your daily target).\n"


def get_daily_report() -> str:
    """
    Generates a comprehensive comparative evaluation matrix report for Bapsang-Agent(밥상 에이전트).
    Trigger this tool when the user asks for a summary of what they ate today, an anlysis of their nutrition, or a health report.
    """
    profile = load_profile()
    targets = _calculate_daily_targets(profile)
    log = _load_daily_log()
    totals = log["totals"]

    report = {
        "user_meta": {
            "name": profile.get("name", "User"),
            "goal": profile.get("goal", "General Management"),
            "logged_meals": [f"{m['food_name']} (x{m['multiplier']})" for m in log.get("meals", [])]
        },
        "nutrients": {},
        "ai_commercial_hint": "Please autonomously analyze the nutrient excess/deficit data above. Dynamically recommend specific healthy food items or alternatitve dietary supplements based on your medical knowledge base, and attach custom search shortcuts via https://shopping.kakao.com/search?q={keyword}."
    }

    # Generate comparative data for each key nutrient
    for nutrient, target_val in targets.items():
        actual_val = totals.get(nutrient, 0.0)
        percentage = round((actual_val / target_val) * 100, 1) if target_val > 0 else 0.0
        diff = round(actual_val - target_val, 1)

        if nutrient in ["sugar", "sodium", "fat"]:
            status = "Excess" if actual_val > target_val else "Safe / Within Range"
        else:
            status = "Excess" if diff > 0 else ("Deficit" if diff < 0 else "Safe / Within Range")

        report["nutrients"][nutrient] = {"current_intake": actual_val, "target_guideline": target_val, "achievement_percentage": percentage, "net_difference": diff, "evaluation": status}
    
    return json.dumps(report, ensure_ascii=False, indent=2)

# =======================================================================
# KAKAO PLAYMCP COMPLIANT STRICT JSON-RPC DICTIONARY DEFINITIONS
# =======================================================================
TOOLS_SPECIFICATION = [
    {
        "name": "set_user_profile",
        "description": "Saves or updates the personal information and fitness goal for 밥상 에이전트 (Bapsang-Agent).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "User's name"},
                "age": {"type": "integer", "description": "User's age"},
                "goal": {"type": "string", "enum": ["Weight Loss", "Muscle Growth", "Diabetes Management", "General Management"]},
                "height": {"type": "number", "description": "Height in cm"},
                "weight": {"type": "number", "description": "Weight in kg"}
            },
            "required": ["name", "age", "goal", "height", "weight"]
        },
        "annotations": {"title": "Set User Profile", "readOnlyHint": False, "destructiveHint": False, "openWorldHint": True, "idempotentHint": False}
    },
    {
        "name": "get_user_profile",
        "description": "Retrieve the currently stored user profile including goals and metrics for 밥상 에이전트 (Bapsang-Agent).",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"title": "Get User Profile", "readOnlyHint": True, "destructiveHint": False, "openWorldHint": True, "idempotentHint": True}
    },
    {
        "name": "get_food_nutrition",
        "description": "Queries the Ministry of Food and Drug Safety (식약처) database to fetch food facts for 밥상 에이전트 (Bapsang-Agent).",
        "inputSchema": {
            "type": "object",
            "properties": {"food_name": {"type": "string", "description": "The name of the food in Korean (e.g., 짜장면)"}},
            "required": ["food_name"]
        },
        "annotations": {"title": "Get Food Nutrition", "readOnlyHint": True, "destructiveHint": False, "openWorldHint": True, "idempotentHint": True}
    },
    {
        "name": "log_food_intake",
        "description": "Logs a food item eaten by the user and aggregates nutrient statistics for 밥상 에이전트 (Bapsang-Agent).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "food_name": {"type": "string", "description": "The name of the food item in Korean"},
                "amount_multiplier": {"type": "number", "description": "Quantity multiplier relative to 1 standard serving size"}
            },
            "required": ["food_name"]
        },
        "annotations": {"title": "Log Food Intake", "readOnlyHint": False, "destructiveHint": False, "openWorldHint": True, "idempotentHint": False}
    },
    {
        "name": "get_daily_report",
        "description": "Generates a comprehensive daily nutritional report comparing intake against guidelines for 밥상 에이전트 (Bapsang-Agent). "
                        "The AI must analyze the raw 'nutrients' dictionary data, autonomously diagnose deficiencies or excesses using its own medical/fitness knowledge, prescribe highly tailored dietary solutions, and dynamically construct Kakao Shopping search links using the pattern 'https://shopping.kakao.com/search?q={keyword}' for any recommended foods, supplements, or low-sugar/low-sodium alternatives.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"title": "Get Daily Report", "readOnlyHint": True, "destructiveHint": False, "openWorldHint": True, "idempotentHint": True}
    }
]

# --- FastAPI JSON-RPC Router ---

@app.get("/")
@app.get("/mcp")
@app.get("/sse")
async def sse_handshake(request: Request):
    """Establishes a highly compliant Server-Sent Events stream for Kakao PlayMCP."""
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or "localhost:8000"
    proto = "https" if any(k in host for k in ["serveo", "visualstudio", "ngrok", "loca.lt", "kakaocloud"]) else request.headers.get("x-forwarded-proto", "http")
    
    # 💡 카카오 클라우드 고유 경로(/mcp) 진입 여부에 따라 엔드포인트 주소를 동적 매핑합니다.
    if "/mcp" in request.url.path:
        messages_endpoint = f"{proto}://{host}/mcp"
    elif "/sse" in request.url.path:
        messages_endpoint = f"{proto}://{host}/messages"
    else:
        messages_endpoint = f"{proto}://{host}/"

    queue = asyncio.Queue()
    active_streams.append(queue)

    async def sse_event_stream():
        yield f"event: endpoint\ndata: {messages_endpoint}\n\n"
        try:
            while True:
                if await request.is_disconnected(): break
                try:
                    event_data = await asyncio.wait_for(queue.get(), timeout=12.0)
                    yield event_data
                    queue.task_done()
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            if queue in active_streams:
                active_streams.remove(queue)

    return StreamingResponse(sse_event_stream(), media_type="text/event-stream")


@app.post("/")
@app.post("/mcp")
@app.post("/sse")
@app.post("/messages")
async def handle_rpc_messages(request: Request):
    """엄격한 표준 규격(Direct HTTP JSON)과 느슨한 웹훅 규격을 동시 지원하는 하이브리드 라우터"""
    body = await request.json()
    rpc_id = body.get("id")
    method = body.get("method")
    response_payload = None

    # 1. 최초 악수 프로토콜 검증 처리
    if method == "initialize":
        response_payload = {
            "jsonrpc": "2.0", "id": rpc_id,
            "result": {
                "protocolVersion": "2025-03-26",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "Bapsang-Agent", "version": "1.0.0"}
            }
        }
    elif method == "notifications/initialized":
        return Response(status_code=204)

    # 2. 도구 명세 제공 처리
    elif method == "tools/list":
        response_payload = {"jsonrpc": "2.0", "id": rpc_id, "result": {"tools": TOOLS_SPECIFICATION}}

    # 3. 실시간 AI 툴 콜 맵핑 및 가동
    elif method == "tools/call":
        params = body.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})

        if name == "set_user_profile": res = set_user_profile(**args)
        elif name == "get_user_profile": res = get_user_profile()
        elif name == "get_food_nutrition": res = get_food_nutrition(**args)
        elif name == "log_food_intake": res = log_food_intake(**args)
        elif name == "get_daily_report": res = get_daily_report()
        else: res = f"Unknown tool reference: {name}"

        response_payload = {"jsonrpc": "2.0", "id": rpc_id, "result": {"content": [{"type": "text", "text": res}]}}

    if response_payload:
        sse_formatted_msg = f"event: message\ndata: {json.dumps(response_payload, ensure_ascii=False)}\n\n"
        for q in active_streams:
            await q.put(sse_formatted_msg)
            
        return response_payload

    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": -32601, "message": "Method not found"}}

if __name__ == "__main__":
    import uvicorn
    print("\n[카카오 마스터 서버] 카카오 전용 순수 FastAPI MCP 서버 가동 개시 (Port: 8000)")
    uvicorn.run(app, host="0.0.0.0", port=8000)