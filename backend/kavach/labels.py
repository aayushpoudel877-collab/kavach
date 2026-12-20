from pathlib import Path

LABELS = ["safe", "wallet_kyc", "lottery_prize", "job_abroad", "otp_bank", "loan_app", "romance_investment", "impersonation"]
TYPE_NAMES = {
    "wallet_kyc": "Fake wallet / bank KYC",
    "lottery_prize": "Fake lottery or prize",
    "job_abroad": "Fake job offer",
    "otp_bank": "OTP / PIN theft",
    "loan_app": "Loan app scam",
    "romance_investment": "Investment or romance scam",
    "impersonation": "Someone pretending to be family, police or an office",
}
TYPE_NAMES_NE = {
    "wallet_kyc": "नक्कली वालेट / बैंक KYC",
    "lottery_prize": "नक्कली चिट्ठा वा पुरस्कार",
    "job_abroad": "नक्कली जागिर",
    "otp_bank": "OTP / PIN चोरी",
    "loan_app": "ऋण एप ठगी",
    "romance_investment": "लगानी वा प्रेम ठगी",
    "impersonation": "परिवार, प्रहरी वा कार्यालय भएको नाटक",
}
MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
