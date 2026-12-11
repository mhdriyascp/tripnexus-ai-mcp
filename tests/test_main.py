"""Interactive smoke test that runs a full planner request against live services.

Run from the repository root with ``uv run python tests/test_main.py`` after
configuring PostgreSQL and the required API keys.
"""

from backend import run_travel_agent
from tools.flight_tool import search_flights
from tools.tavily_search_tool import tavily_search

#esponse  = tavily_search("Best Hotels In Kerala")

# response = search_flights("Plan a 7 days Japan trip from india kerala")
# print(response)


user_input = input("Enter travel request: ")

response = run_travel_agent(
    user_input=user_input,
    thread_id="test_user"
)

print("\nFINAL RESPONSE:\n")
print(response["answer"])
