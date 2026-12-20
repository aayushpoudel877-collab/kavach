# Feature Specification: Kavach — scam message checker for Nepal

**Feature Branch**: `011-kavach-scam-checker`

**Created**: 2026-12-17

**Status**: Draft

**Input**: User description: "Kavach: a scam-message checker for Nepal. People get scam SMS, Viber and Facebook messages in Nepali, English and Neplish (fake eSewa/Khalti KYC, NTC/Ncell lottery prizes, foreign-employment job offers, fake bank OTP requests, loan apps, romance/investment scams). Existing spam filters only understand English and give no explanation. Kavach lets anyone paste a suspicious message and get a risk score from a classical ML model, a second opinion from a deep learning model, the scam type, red-flag phrases, and a plain-language explanation plus next steps grounded by retrieval over a knowledge base of Nepali scam patterns and official advice. Free local or free hosted language model when available, built-in answer otherwise. Full stack, tests, Docker, public GitHub repo."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Check a suspicious message (Priority: P1)

A person receives a message such as "Tapai ko eSewa account block hudai cha, KYC update garna yo link ma click garnus" and pastes it into Kavach. Within a few seconds they see a clear verdict (Likely scam / Suspicious / Looks safe), a risk percentage, and the scam type (for example "Fake wallet KYC").

**Why this priority**: This is the core job. Without it nothing else matters.

**Independent Test**: Paste known scam and known normal messages; the verdict matches for each.

**Acceptance Scenarios**:

1. **Given** a fake KYC message in Neplish, **When** the user checks it, **Then** the verdict is "Likely scam" and the type is wallet/bank KYC.
2. **Given** a normal message ("Bhai, aaja beluka khana khana aau"), **When** checked, **Then** the verdict is "Looks safe".
3. **Given** a message in Devanagari Nepali promising a lottery prize, **When** checked, **Then** the verdict is "Likely scam" with type "Lottery / prize".

---

### User Story 2 - Understand why and what to do (Priority: P2)

Under the verdict the user sees the red-flag phrases highlighted in their message, a short explanation in plain words of how this scam works, and concrete next steps (do not share OTP, report to Nepal Police Cyber Bureau, call the bank on its official number). The explanation cites the knowledge-base entries it used.

**Why this priority**: A score alone does not protect a grandparent; knowing why and what to do does.

**Independent Test**: Check a scam message; the explanation names the scam pattern, lists at least two next steps, and shows its sources.

**Acceptance Scenarios**:

1. **Given** a scam verdict, **When** results show, **Then** at least one red-flag phrase from the message is highlighted.
2. **Given** no language model is reachable, **When** a message is checked, **Then** the explanation is still shown, built from the retrieved entries.

---

### User Story 3 - Second opinion and transparency (Priority: P3)

The user (or a curious student) can see that two independent models scored the message, each with its own percentage, and whether they agree.

**Why this priority**: Builds trust and shows how the decision was made; not needed for the basic warning.

**Independent Test**: Check a message; both model scores are shown and the final verdict is derived from them.

**Acceptance Scenarios**:

1. **Given** any checked message, **When** results show, **Then** both model scores appear with a short label of what each model is.

---

### User Story 4 - Check a screenshot (Priority: P2)

Many scams arrive as images or forwarded screenshots on Viber, WhatsApp and Facebook. The user uploads or pastes a screenshot; Kavach reads the Nepali and English text from it and checks it like a typed message, showing the text it read.

**Independent Test**: Upload a screenshot of a KYC scam message; the read text appears and the verdict is "Likely scam".

---

### User Story 5 - Check links and see community reports (Priority: P2)

Every link, phone number and wallet ID in the message is pulled out. Links get their own risk check (look-alike of an official Nepali bank or wallet domain, short links, risky endings). Each item shows how many people have reported it. After a check, the user can report the scam in one tap, which helps the next person.

**Independent Test**: Check a message with `esewa-kyc-update.com`; the link is marked as imitating eSewa. Report it; checking again shows 1 report.

---

### User Story 6 - Ask a follow-up (Priority: P3)

After the verdict the user can ask questions such as "Maile OTP diye, aba ke garne?" and get an answer grounded in the knowledge base, streamed as it is written.

**Independent Test**: Ask "I already paid the fee, what now?"; the answer cites knowledge-base entries and lists steps.

---

### User Story 7 - Use it the way elderly users can (Priority: P2)

The interface switches between Nepali and English, reads the verdict aloud, and can be installed on an Android phone so a message can be shared straight from the SMS app into Kavach.

**Independent Test**: Switch to Nepali; all labels change. Open the share link with `?text=...`; the message is filled in and checked.

---

### User Story 8 - Help the models learn (Priority: P3)

The user can mark whether the verdict was right. With explicit consent the message text is saved as a labelled example for the next training run; without consent only the vote is saved. A public trends page shows which scam types are being reported most.

### Edge Cases

- Empty message or only whitespace: the check is refused with a friendly prompt.
- Very long message (over 2,000 characters): refused with a message saying the limit.
- Message containing only a link: still scored; links to non-official domains count as a red flag.
- Models disagree strongly: verdict is "Suspicious" rather than safe.
- Language model slow or down: fall back to the built-in explanation within a short time limit.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Users MUST be able to paste a message of 1–2,000 characters in Nepali (Devanagari), romanized Nepali, English or a mix, and submit it for checking.
- **FR-002**: System MUST return a verdict (Likely scam / Suspicious / Looks safe), a combined risk percentage, and the most likely scam type.
- **FR-003**: System MUST score each message with two independent models (one classical, one neural) and show both scores.
- **FR-004**: System MUST list red-flag phrases found in the message (links, OTP/PIN requests, urgency, prize wording, fees up front, account-block threats).
- **FR-005**: System MUST retrieve the most relevant knowledge-base entries for the message and give an explanation and next steps based on them, with the entry titles shown as sources.
- **FR-006**: System MUST use only free language models (local or free hosted) for the explanation, and MUST fall back to a built-in explanation built from retrieved entries when none answers.
- **FR-007**: System MUST NOT store submitted messages, except when the user explicitly consents to share one as a training example.
- **FR-010**: System MUST accept a PNG/JPEG/WebP screenshot up to 5 MB and extract Nepali and English text from it.
- **FR-011**: System MUST extract links, phone numbers and wallet IDs, score each link for impersonation of official Nepali domains, and show community report counts for each item.
- **FR-012**: Users MUST be able to report a scam's links, numbers and wallet IDs; one report per item per person per day; reporter identity stored only as a salted hash.
- **FR-013**: System MUST highlight which words most raised the scam score (model attribution), in addition to rule-based red flags.
- **FR-014**: System MUST answer follow-up questions grounded in retrieved knowledge-base entries, streaming the answer, with a built-in answer when no free model is reachable.
- **FR-015**: The interface MUST be available in Nepali and English, read the verdict aloud, and be installable with a share target.
- **FR-016**: System MUST rate-limit requests per client to protect the free service.
- **FR-008**: The knowledge base and training examples MUST be original writing; official advice is paraphrased with the agency named.
- **FR-009**: The project MUST include scripts to retrain both models, automated tests, a container build, and a README.

### Key Entities

- **Message check**: the submitted text, the two model scores, combined score, verdict, scam type, red flags, explanation, sources.
- **Knowledge-base entry**: title, scam type, how it works, warning signs, what to do, source agency.
- **Training example**: text, label (scam / safe), scam type.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: On a held-out test set, the combined verdict catches at least 90% of scam messages with at most 10% of safe messages flagged as "Likely scam".
- **SC-002**: A user gets a verdict within 3 seconds when no language model is used, and within 20 seconds with one.
- **SC-003**: Every scam verdict shows at least one red flag, at least two next steps and at least one source.
- **SC-005**: On held-out templates the transformer model alone beats the classical model on macro-F1 across scam types.
- **SC-006**: A screenshot check returns within 15 seconds on a normal laptop CPU.
- **SC-004**: A first-time user can check a message with one paste and one click.

## Assumptions

- No public labelled dataset of Nepali scam messages exists, so v1 trains on an original, generated set of example messages; accuracy on real-world messages will be lower than on the test set, and the README says so.
- No user accounts. Community reports are anonymous and not forwarded to authorities automatically.
- The repository is public on the user's GitHub account, as requested.
- Kavach is advice, not a guarantee; the UI says so.
