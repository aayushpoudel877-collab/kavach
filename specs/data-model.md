# Data model: Kavach

## Training example (`backend/data/messages.csv`)
| field | type | rule |
|---|---|---|
| text | string | 1–2,000 chars |
| template | string | `label:index`, used to hold out whole templates when testing |
| label | enum | `safe`, `wallet_kyc`, `lottery_prize`, `job_abroad`, `otp_bank`, `loan_app`, `romance_investment` |

## Knowledge-base entry (`backend/kb/entries.json`)
| field | type |
|---|---|
| id | string |
| type | one of the scam labels, or `general` |
| title | string |
| how_it_works | string |
| warning_signs | list of strings |
| what_to_do | list of strings |
| example | string |
| source | agency name the advice follows (e.g. "Nepal Police Cyber Bureau") |

## Message check (API response, not stored)
See [contracts/api.md](contracts/api.md). `verdict` ∈ {`likely_scam`, `suspicious`, `safe`}.
