from locust import HttpUser, task, between
class MenuUser(HttpUser):
    wait_time = between(0.01, 0.05)
    @task
    def menu(self): self.client.get("/menu/items")
