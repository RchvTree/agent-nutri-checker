import json
import os
import requests
from fastmcp import FastMCP
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("PUBLIC_DATA_API_KEY")

# Initialize the MCP Server with the tool name
mcp = FastMCP("Bapsang-Agent")

# File path to store temporary user profile data for local testing
PROFILE_FILE = "user_profile.json"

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

# Register MCP tool to set or update the user profile
@mcp.tool()
def set_user_profile(name: str, age: int, goal: str, height: float, weight: float) -> str:
    """
    Saves or updates the user's personal information and fitness goal.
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

# Register MCP tool to fetch the current user profile
@mcp.tool()
def get_user_profile() -> str:
    """
    Retrieve the currently stored user profile including personal details and health goals.
    Trigger this tool before analyzing meals to provide personalized nutrition feedback.
    """
    profile = load_profile()
    return (
        f"Current User Profile - Name: {profile['name']}, Age: {profile['age']}, Goal: {profile['goal']}, Height: {profile['height']} cm, Weight: {profile['weight']} kg."
    )

# Register MCP tool to fetch nutrition facts from the Government API
@mcp.tool()
def get_food_nutrition(food_name: str) -> str:
    """
    Queries the Ministry of Food and Drug Safety (식약처) database to get nutrition facts for a given food item.
    Trigger this tool whenever the user mentions a food item they ate to analyze its nutritional content.

    :param food_name: The name of the food in Korean (e.g., "짜장면", "닭가습살", "김치찌개")
    """
    if not API_KEY:
        return "Error: Government API Key is missing in the server configuration. Please set the PUBLIC_DATA_API_KEY environment variable."
    
    # Open API Endpoint for Food Nutrition Database
    url = "http://apis.data.go.kr/1471000/FoodNtrIrdntInfoService1/getFoodNtrItmList1"

    # Request parameters according to the government data spec
    params = {
        "serviceKey": API_KEY,
        "desc_kor": food_name, # Food name query
        "pageNo": "1",
        "numOfRows": "1", # Get only the first matching result
        "type": "json",
    }

    try:
        response = requests.get(url, params=params, timeout=5)

        # Check if the HTTP request was successful
        if response.status_code != 200:
            return f"Error: Failed to connect to the Nutrition Database (HTTP {response.status_code})."
        
        data = response.json()

        # Parse the JSON response based on the API structure
        body = data.get("body", {})
        items = body.get("items", [])

        if not items:
            return f"No nutritional data found for '{food_name}'. Please try a different or simpler food name"
        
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
    
    except requests.exceptions.Timeout:
        return "Error: The request to the Nutrition Database timed out. Please try again later."
    except Exception as e:
        return f"An unexpected error occurred while fetching nutrition data: {str(e)}"

if __name__ == "__main__":
    mcp.run()