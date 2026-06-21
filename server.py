import json
import os
from fastmcp import FastMCP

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
    :param goal: User's fitness goal. Must be one of: "Weight Loss", "Muscle Growth", or "General Management" (e.g., "Weight Loss")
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

if __name__ == "__main__":
    mcp.run()