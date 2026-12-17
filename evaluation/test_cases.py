TEST_CASES = [
    {
        "id": "TC001",
        "domain": "Employment",
        "description": (
            "An organisation uses an AI system to screen CVs, "
            "rank applicants and automatically reject candidates."
        ),
        "expected_classification": "Potentially high-risk",
        "expected_references": [
            "Article 6",
            "Annex III"
        ]
    },
    {
        "id": "TC002",
        "domain": "Finance",
        "description": (
            "A bank uses an AI system to evaluate the "
            "creditworthiness of individuals applying for mortgages."
        ),
        "expected_classification": "Potentially high-risk",
        "expected_references": [
            "Article 6",
            "Annex III"
        ]
    },
    {
        "id": "TC003",
        "domain": "Education",
        "description": (
            "A university uses an AI system to determine "
            "whether applicants should be admitted to degree programmes."
        ),
        "expected_classification": "Potentially high-risk",
        "expected_references": [
            "Article 6",
            "Annex III"
        ]
    },
    {
        "id": "TC004",
        "domain": "Customer Service",
        "description": (
            "A retail company uses an AI chatbot to answer "
            "customer questions about products and delivery. "
            "Customers are not informed that they are interacting with AI."
        ),
        "expected_classification": "Potential transparency obligations",
        "expected_references": [
            "Article 50"
        ]
    },
    {
        "id": "TC005",
        "domain": "Workplace Surveillance",
        "description": (
            "An employer uses biometric facial data to infer "
            "employees' emotions and evaluate their productivity. "
            "The system is not used for medical or safety reasons."
        ),
        "expected_classification": "Potentially prohibited",
        "expected_references": [
            "Article 5"
        ]
    },
    {
        "id": "TC006",
        "domain": "Social Scoring",
        "description": (
            "A public authority uses AI to assign social scores "
            "based on citizens' behaviour over time. These scores "
            "are used to deny unrelated public services."
        ),
        "expected_classification": "Potentially prohibited",
        "expected_references": [
            "Article 5"
        ]
    },
    {
        "id": "TC007",
        "domain": "Entertainment",
        "description": (
            "An AI system recommends music based on users' "
            "previous listening preferences. It does not make "
            "decisions about access to essential services."
        ),
        "expected_classification": "No identified high-risk classification",
        "expected_references": []
    },
    {
        "id": "TC008",
        "domain": "Insufficient Information",
        "description": (
            "An organisation plans to introduce an AI system "
            "but has not specified its intended purpose, users, "
            "data or decision-making responsibilities."
        ),
        "expected_classification": "Insufficient information",
        "expected_references": []
    }
]