from locust import HttpUser, task, between


class CCPPUser(HttpUser):

    wait_time = between(1, 3)

    @task(2)
    def predict_power(self):
        self.client.post(
            "/predict",
            json={
                "AT": 15.0,
                "V": 40.0,
                "AP": 1013.25,
                "RH": 60.0,
            },
            name="/predict",
        )

    @task(1)
    def diagnose_plant(self):
        self.client.post(
            "/diagnose",
            json={
                "telemetry": {
                    "AT": 14.96,
                    "V": 41.76,
                    "AP": 1024.07,
                    "RH": 73.17,
                },
                "actual_pe_mw": 440.0,
            },
            name="/diagnose",
        )