class AgentDetails:
    def __init__(self):
        self.agent_details = {}

    def build_agent(self):
        agent_username = input("Please provide your Agent name: ")
        agent_character = input("Please provide characteristics of your agent: ")
        model_label = int(input("Please select one of the models below:\nEnter 1 for model-small\nEnter 2 for model-medium\nEnter 3 for model-large\n"))
        
        if model_label == 1:
            model_name = "small"
        elif model_label == 2:
            model_name = "medium"
        elif model_label == 3:
            model_name = "large"
        else:
            model_name = "unknown"

        self.agent_details['agent_username'] = agent_username
        self.agent_details['agent_character'] = agent_character
        self.agent_details['model_name'] = model_name
        return self.agent_details