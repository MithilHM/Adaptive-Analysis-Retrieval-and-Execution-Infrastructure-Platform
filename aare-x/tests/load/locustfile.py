import random
from locust import HttpUser, task, between

# Load testing user simulating AARE-X Admin traffic
class AAREXLoadTester(HttpUser):
    # Simulated sleep time between requests (1 to 3 seconds)
    wait_time = between(1, 3)
    
    # Pre-calculated developer token for auth mapping bypass in dev mode
    # Secret: supersecretkeythatisverysecureandlong12345!
    # User: loadtester, Roles: ADMIN, QUERY_SUBMIT, QUERY_READ
    auth_token = (
        "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9."
        "eyJ1c2VyX2lkIjoibG9hZHRlc3RlciIsImVtYWlsIjoibG9hZEBhYXJleC5pbyIs"
        "InJvbGVzIjpbIkFESU1OIiwiUVVFUllfU1VCTUlUIiwiUVVFUllfUkVBRCJdLCJleHAiOjE4MDExNTUzOTF9."
        "08csw3lA6c6h176iL7o0z0LdG-D55l7XFp6Q7y0v414"
    )

    def on_start(self):
        """ Runs upon load test worker startup """
        self.headers = {
            "Authorization": f"Bearer {self.auth_token}",
            "Content-Type": "application/json"
        }
        
    @task(3)
    def check_system_health(self):
        """ Periodically hit the gateway health checker """
        self.client.get("/api/v1/health", name="System Health Poller")

    @task(1)
    def submit_preset_queries(self):
        """ Run random query profiles through the adaptive gateway """
        test_queries = [
            "Find overlapping user auth scopes between AWS Cognito and OAuth2 database tables",
            "SELECT COUNT(*), region FROM user_activities WHERE duration > 300 GROUP BY region",
            "Check memory anomalies on node-a container-4903 from 10:00 to 11:00",
            "List all active user profile database tables and primary schemas"
        ]
        
        payload = {
            "query_text": random.choice(test_queries),
            "token_budget": 8000,
            "latency_budget_ms": 3000,
            "metadata": {
                "verification_enabled": True
            }
        }
        
        self.client.post(
            "/api/v1/query", 
            json=payload, 
            headers=self.headers, 
            name="Submit Query"
        )
