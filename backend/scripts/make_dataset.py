"""Generate the labelled training set from original templates.

No public labelled set of Nepali scam messages exists, so every message here is
written from scratch: templates in English, romanized Nepali (Neplish) and
Devanagari, filled with random names, amounts and links. Devanagari templates are
also transliterated to Roman script, because people type the same scam both ways.
Safe messages include look-alikes (real OTP deliveries, wallet receipts, bank
credits) so the models must learn more than "mentions eSewa = scam".

Consented community examples in data/community.csv are appended when present.
"""
import csv
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kavach.text import transliterate  # noqa: E402

random.seed(42)
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "messages.csv"
COMMUNITY = ROOT / "data" / "community.csv"

FILL = {
    "wallet": ["eSewa", "Khalti", "IME Pay", "Fonepay", "esewa", "khalti", "MyPay"],
    "bank": ["Nabil Bank", "NIC Asia", "Global IME Bank", "Everest Bank", "NMB Bank", "Himalayan Bank",
             "Rastriya Banijya Bank", "Siddhartha Bank", "Kumari Bank", "Prabhu Bank", "Sanima Bank"],
    "telco": ["NTC", "Ncell", "Nepal Telecom", "Namaste"],
    "amt": ["5,000", "25,000", "50,000", "1,00,000", "2,50,000", "10 lakh", "5 lakh", "75,000", "15,000", "3,00,000"],
    "small": ["500", "999", "1,500", "2,000", "3,500", "750", "1,200"],
    "link": ["esewa-kyc-update.com", "bit.ly/kyc-np", "khalti-verify.net", "ncell-prize.info", "tinyurl.com/np-job",
             "nabil-secure-login.com", "ime-pay-kyc.xyz", "gift-ntc.online", "loan-turunta.app", "invest-np.co",
             "esewa.np-verify.site", "nicasia-update.top", "ntc-lucky.click", "khalti.com.np-secure.live",
             "https://bit.ly/3xNpL0an", "www.nepal-jobs-abroad.info", "sbl-kyc.link", "gov-np-visa.online"],
    "phone": ["9801234567", "9812345678", "9861122334", "9745566778", "9708899001", "9849012345", "9767788990"],
    "country": ["Malaysia", "Qatar", "Dubai", "Japan", "Korea", "Poland", "Romania", "Croatia", "Saudi", "Portugal", "Australia"],
    "name": ["Ram", "Sita", "Hari", "Gita", "Bikash", "Anita", "Suman", "Puja", "Rajesh", "Kabita", "Nabin", "Sarita"],
    "otp": ["482913", "1934", "775201", "6620", "309184", "51420"],
    "day": ["aaja", "bholi", "parsi", "today", "tomorrow", "Sunday", "Friday"],
    "place": ["Kathmandu", "Pokhara", "Butwal", "Biratnagar", "Chitwan", "Dharan", "Lalitpur", "Hetauda"],
    "rel": ["mama", "dai", "didi", "bhai", "uncle", "babu", "kaka"],
}

T = {
    "wallet_kyc": [
        "Dear customer, your {wallet} account will be blocked within 24 hours. Update KYC now: {link}",
        "Tapai ko {wallet} account block hudai cha. KYC update garna yo link ma click garnus {link}",
        "{wallet} KYC pending! Account suspend hune bhayo, turuntai verify garnus: {link}",
        "तपाईंको {wallet} खाता २४ घण्टाभित्र बन्द हुनेछ। KYC अपडेट गर्न यो लिंकमा क्लिक गर्नुहोस् {link}",
        "Your {bank} mobile banking is locked due to incomplete KYC. Verify here {link} to avoid suspension",
        "{bank} ko KYC expire bhayo. Account chalu rakhna aaja nai {link} ma gayera details halnus",
        "Namaste, ma {wallet} office bata. Tapai ko KYC verify garna PIN ra OTP pathaunus hai",
        "{wallet} बाट सूचना: तपाईंको KYC अधुरो छ। खाता बचाउन {link} मा लगइन गर्नुहोस्",
        "URGENT: {wallet} wallet freeze notice. Re-verify citizenship and MPIN at {link}",
        "{wallet} account deactivate huna lageko cha, call garnus {phone} ra verification code bhannus",
        "Notice from Nepal Rastra Bank: all {wallet} users must re-register before {day}. Visit {link}",
        "{bank} अनलाइन बैंकिङ निलम्बित गरिएको छ। पुनः सक्रिय गर्न {link} मा विवरण भर्नुहोस्",
        "Your {wallet} wallet has been limited. Upload citizenship photo and login details at {link}",
        "Hajur ko {bank} account ma suspicious activity dekhiyo, login garera confirm garnus {link}",
        "{wallet} update: naya niyam anusar KYC form bharnus natra balance freeze huncha {link}",
        "प्रिय ग्राहक, तपाईंको {wallet} वालेट रोक्का हुँदैछ। तुरुन्तै {phone} मा सम्पर्क गर्नुहोस्",
        "{wallet} security team: unusual login. Confirm it's you by entering MPIN here {link}",
    ],
    "lottery_prize": [
        "Congratulations! Your {telco} number won Rs {amt} in the lucky draw. Claim at {link}",
        "Badhai cha! Tapai ko number {telco} lucky draw ma Rs {amt} jitnu bhayo. Claim garna {phone} ma call garnus",
        "बधाई छ! तपाईंको {telco} नम्बरले रु {amt} को पुरस्कार जित्यो। दाबी गर्न {link} मा जानुहोस्",
        "You are selected winner of {telco} Dashain offer Rs {amt}. Pay Rs {small} processing fee to receive",
        "{telco} 25 barsa anniversary prize: Rs {amt} + iPhone. Tax Rs {small} {wallet} ma pathaunus {phone}",
        "Dear {name}, your SIM won a car in {telco} bumper draw. Send Rs {small} for delivery charge to {phone}",
        "तपाईंले {telco} उपहार योजनामा मोटरसाइकल जित्नुभयो। दर्ता शुल्क रु {small} {wallet} मा पठाउनुहोस्",
        "Lucky customer! Spin and win Rs {amt} cash from {wallet}. Click {link} now, offer ends today",
        "Tapai ko facebook id le Rs {amt} jitnu bhayo! Prize line ko lagi {link} ma register garnus",
        "KBC Nepal lottery: your number selected for Rs {amt}. Contact manager {phone} on WhatsApp",
        "{wallet} Tihar dhamaka: tapai ko account le scooter jityo! Customs ra tax Rs {amt} tirnu parcha",
        "तपाईंको मोबाइल नम्बर भाग्यशाली विजेता छ, रु {amt} नगद पुरस्कार। सम्पर्क {phone}",
        "Daraz anniversary: you won a free iPhone. Pay only Rs {small} shipping at {link}",
        "Badhai! Tapai ko naam ma gift card Rs {amt} aayeko cha, activate garna {phone} ma Rs {small} pathaunus",
        "Your email won $500,000 in the international lottery. Send passport copy and fee Rs {amt}",
    ],
    "job_abroad": [
        "Urgent vacancy in {country}! Salary Rs {amt} per month, free visa. Pay Rs {small} for form: {phone}",
        "{country} ma kaam, talab Rs {amt}, demand aayo. Aaja nai passport copy ra Rs {amt} advance pathaunus",
        "{country} जान चाहनुहुन्छ? मासिक रु {amt} तलब, म्यानपावर शुल्क अग्रिम {wallet} मा पठाउनुहोस् {phone}",
        "Work permit for {country} guaranteed in 15 days. No interview. Deposit Rs {amt} to confirm seat {link}",
        "Online data entry job, earn Rs {small} per hour from home. Registration fee Rs {small}. WhatsApp {phone}",
        "Ghar mai basera din ko Rs {small} kamaunus! Like garne kaam, join garna Rs {small} fee {link}",
        "Hotel job in {country}, food and room free, visa ready. Only 5 seats left! Send documents and Rs {amt} today",
        "विदेशमा रोजगारी: {country} को लागि भिसा तयार छ, सीट सीमित। अहिले नै रु {amt} जम्मा गर्नुहोस्",
        "{country} driver ko demand, 0 cost visa, tara medical ra ticket ko Rs {amt} pahila pathaunu parcha",
        "Telegram task job: rate hotels and earn Rs {amt} daily. First recharge Rs {small} to unlock tasks {link}",
        "Part time job: YouTube video like garera Rs {small} per task. Join {link}",
        "EPS Korea language test bina {country} pathauchhau, guarantee. Contact {phone}",
        "Europe work visa {country}, salary 1500 euro. Processing fee Rs {amt} hamro account ma halnus",
        "घरबाटै काम गरी महिनाको रु {amt} कमाउनुहोस्। दर्ता शुल्क रु {small} मात्र",
        "Selected for {country} cleaner job. Interview not needed. Pay visa stamping Rs {amt} to {phone}",
    ],
    "otp_bank": [
        "Sir, ma {bank} bata bolya. Tapai ko card block bhayo, aune OTP bhannus ani khulcha",
        "{bank}: suspicious login detected. Share the 6-digit code sent to you with our officer {phone} to secure account",
        "म {bank} बाट बोल्दैछु। तपाईंको खाता सुरक्षित गर्न मोबाइलमा आएको OTP भन्नुहोस्",
        "Galti le tapai ko number ma OTP gayo, please tyo code malai pathaidinus na {phone}",
        "Hello {name}, I sent you Rs {amt} by mistake on {wallet}. Please send back, I also need the OTP code",
        "Your ATM card will expire. Reply with card number, expiry and PIN to {bank} helpdesk {phone}",
        "{wallet} cashback Rs {small} pending. Verify with OTP received now, share with agent on {phone}",
        "Bhai, {wallet} ma paisa halna khojeko, OTP tapai ko number ma gayo, ekchhin bhanidinu na",
        "Ma {telco} office bata, tapai ko SIM upgrade garna 4 digit code aaucha, tyo bhannus",
        "तपाईंको मोबाइलमा आएको ६ अंकको कोड हामीलाई भन्नुहोस्, नत्र सिम बन्द हुन्छ",
        "{bank} customer care: to stop the Rs {amt} transaction, tell us the OTP you just received",
        "Mistake le tapai ko {wallet} ma Rs {amt} pathaye, return garnus ra aayeko code pathaunus please",
        "Dear user, confirm your identity: reply with the verification code and your MPIN",
        "Viber ko code galti le tapai ko phone ma gayo, tyo 6 digit pathaidinu hai {name} dai",
        'Hello sir, {bank} fraud department. Someone is withdrawing Rs {amt} from your account. To block it, read me the code we just sent',
        '{wallet} refund team: we will return Rs {small} to you, please tell the OTP that comes to your mobile now',
        'मेरो नम्बरबाट तपाईंको मोबाइलमा गल्तीले कोड गयो, कृपया त्यो कोड पठाइदिनुहोस्',
        'Dai, ma {wallet} agent, tapai ko account verify garna message ma aayeko 4 anka bhannus',
        'Your debit card is temporarily blocked. Our officer will call you, give him the OTP to unblock it',
        'Hi {name}, I am logging into our family {wallet} account, a code went to your phone, send it fast',
        '{telco} customer care: e-SIM activation ko lagi tapai ko phone ma aayeko code bhannus',
    ],
    "loan_app": [
        "Instant loan Rs {amt} without documents! Download app {link}, approval in 5 minutes",
        "Bina dhito loan Rs {amt}, citizenship matra chahincha. App install garnus {link}",
        "बिना धितो तुरुन्तै ऋण रु {amt}। एप डाउनलोड गर्नुहोस् {link}",
        "Your loan of Rs {amt} is approved. Pay Rs {small} insurance fee to {wallet} {phone} to release",
        "Loan tirena bhane tapai ko contact list ka sabai lai photo pathaidinchhau. Aaja nai Rs {amt} tirnus",
        "Pre-approved personal loan Rs {amt} at 0% interest. Allow contacts and gallery access in app {link}",
        "तपाईंको ऋण भुक्तानी बाँकी छ। आज नतिरे तपाईंका सबै सम्पर्कलाई जानकारी पठाइनेछ",
        "Rs {amt} loan approved in 10 minutes, no CIB check. File charge Rs {small} first {phone}",
        "Bidhyarthi loan Rs {amt}, interest chaina. Form fee Rs {small} {wallet} ma halnus",
        "Your loan is overdue. We will post your photo on Facebook as fraud unless you pay Rs {amt} today",
        "ऋण स्वीकृत भयो! रकम निकाल्न बीमा शुल्क रु {small} पठाउनुहोस् {phone}",
        "Emergency loan ready, salary slip not needed. Activate with Rs {small} processing fee at {link}",
        "Hamro app bata loan linus, 2 ghanta ma paisa account ma. App le contacts ko permission magcha, allow garnus",
    ],
    "romance_investment": [
        "Hi dear, I am {name} from UK army. I want to send you gift box of $50,000, pay customs Rs {amt}",
        "Daily 10% profit guaranteed! Invest Rs {amt} in crypto with our expert, join {link}",
        "Ma tapai lai maya garchu, Dubai bata gift pathako cha, airport ma customs tirnu paryo Rs {amt}",
        "दैनिक २०% नाफा पक्का! रु {amt} लगानी गर्नुहोस्, विशेषज्ञ समूहमा जोडिनुहोस् {link}",
        "Join our VIP trading group, members earned Rs {amt} this week. Minimum deposit Rs {small} {link}",
        "Double your money in 7 days! Send Rs {amt} to {wallet} {phone} and get Rs {amt} x2 back",
        "Hello, wrong number maybe? You seem nice. I trade gold online, can teach you to earn {amt} fast",
        "Customs office: your parcel from abroad held. Pay clearance Rs {amt} today to {phone} or it returns",
        "Share market ma insider tip: yo IPO ma Rs {amt} halnus, 3 din ma double. Group join {link}",
        "MLM business: 5 jana join garaunus ra mahina ko Rs {amt} kamaunus. Joining Rs {small}",
        "Forex signal group: 95% win rate. Pay Rs {amt} for lifetime membership {link}",
        "म अमेरिकामा डाक्टर हुँ, तिमीलाई उपहार पठाएँ। भन्सार शुल्क रु {amt} तिर्नुपर्छ",
        "Bitcoin mining app: Rs {small} rakhnus, roj Rs {small} kamaunus, withdraw anytime {link}",
        "Dear, I am widow with $2 million inheritance, need your account to transfer. Pay legal fee Rs {amt}",
        "Hey, I saw your profile, you look kind. I'm a nurse in Canada. My crypto coach made me rich, want me to show you?",
        'म तपाईंसँग बिहे गर्न चाहन्छु। नेपाल आउन टिकटका लागि रु {amt} पठाइदिनुस्, पुगेपछि फिर्ता गर्छु',
        'Gold trading app ma Rs {amt} rakhnus, 1 hapta ma 50% munafa. Mero relative le kamaye {link}',
        'We met on Facebook, I am an engineer on an oil ship. Your package has $80,000 and jewellery, pay shipping Rs {amt}',
        'Online stock club: copy our trades, 30% per month sure. VIP fee Rs {small} {link}',
    ],
    "impersonation": [
        "{rel}, ma {name}, yo mero naya number. Ekdam urgent cha, Rs {amt} {wallet} ma pathaidinu na, bholi firta dinchu",
        "Hi it's me, phone haraayo, new number. Hospital ma chu, Rs {amt} chahiyo turuntai {phone}",
        "Mom, I'm in trouble, police le samatyo. Don't tell dad, send Rs {amt} to this {wallet} {phone}",
        "नमस्ते, म प्रहरी कार्यालयबाट। तपाईंको नाममा मुद्दा दर्ता भएको छ, मिलाउन रु {amt} पठाउनुहोस्",
        "This is Nepal Telecom. Your SIM was used in a crime, it will be closed today. Press 1 or call {phone}",
        "Cyber Bureau: tapai ko video viral hudai cha. Hataune bhaye Rs {amt} {phone} ma pathaunus",
        "Ma tapai ko boss {name}, meeting ma chu, call garna mildaina. Turuntai Rs {amt} ko gift card kinera pathau",
        "Customs officer bolya, tapai ko naam ma parcel ma lagu padartha bhetiyo. Case band garna Rs {amt} tirnus",
        "{rel} ko account bata message: abroad ma fasyo, ticket ko lagi Rs {amt} {wallet} ma halnu {phone}",
        "म तिम्रो साथी {name}, नयाँ नम्बर। अप्ठ्यारोमा छु, रु {amt} {wallet} मा पठाइदेऊ न",
        "Inland Revenue Office: tax pending, arrest warrant issued. Pay Rs {amt} today at {link}",
        "Electricity office: your meter will be disconnected tonight. Pay pending Rs {small} to officer {phone}",
        "School bata: tapai ko chora lai accident bhayo, hospital ma deposit Rs {amt} pathaunus {phone}",
        'Hello {rel}, ma {name}, Malaysia bata. Company le salary roko, ghar farkina Rs {amt} pathaidinu {wallet} {phone}',
        "This is your nephew {name}, I'm stuck at the airport, my card isn't working. Can you send Rs {amt} to my friend's {wallet}?",
        'म {rel} बोलेको, फोन बिग्रियो, यो साथीको नम्बर हो। तुरुन्तै रु {amt} चाहियो, पछि दिन्छु',
        "Hi, it's your manager {name}. Need you to buy {wallet} vouchers worth Rs {amt} for a client, I'll refund today",
        'Nepal Police: tapai ko naam ma online fraud ko ujuri parecha, case milauna Rs {amt} jariwana tirnus {phone}',
        'Telecom authority notice: your number will be cut today for illegal use. Pay Rs {small} verification fee to {phone}',
        '{rel}, ma bike accident ma pare, police le Rs {amt} magyo, kasailai nabhannu, {wallet} {phone} ma halnu',
    ],
    "safe": [
        "Bhai, {day} beluka khana khana aau hai",
        "Mummy, ma {place} pugey, sanchai chu",
        "Your {wallet} OTP is {otp}. Do not share this code with anyone, including {wallet} staff.",
        "{bank}: Rs {small} debited from your a/c via mobile banking on {day}. Bal available in app.",
        "Dear customer, Rs {amt} has been credited to your {bank} account. Thank you for banking with us.",
        "{wallet}: You have paid Rs {small} to NEA for electricity bill. Txn ID 8823{otp}",
        "आज बेलुका ६ बजे मिटिङ छ, समयमै आउनुहोला",
        "ममी, म {place} पुगें, चिन्ता नगर्नुहोस्",
        "{telco}: Your recharge of Rs {small} is successful. Thank you.",
        "{telco}: Data pack 10GB activated, valid for 28 days.",
        "Hi {name}, can you send me the notes from {day}'s class?",
        "{name} dai, {day} ko meeting cancel bhayo hai",
        "Class {day} 7 baje bata suru huncha, sabai samayama aaunus",
        "Happy birthday {name}! Have a great year ahead",
        "Hajur ko order {place} pugeko cha, {day} delivery huncha. Cash on delivery Rs {small}.",
        "Reminder: your dentist appointment is on {day} at 10 AM.",
        "{bank} never asks for your PIN or OTP. Report suspicious calls to our official hotline.",
        "Your {wallet} login OTP is {otp}. Valid for 5 minutes. Never share it.",
        "Did you reach home safely? Call me when free",
        "{day} school bida cha re, {name} le bhanyo",
        "बधाई छ {name}! SEE मा राम्रो नतिजा आयो",
        "{wallet}: Rs {small} received from {name}. Remarks: khana ko paisa",
        "Bro {day} futsal khelna jaam? 4 baje {place} ma",
        "Office ko report pathaideko chu, check garnus hai",
        "The Ncell office in {place} is open on Saturday this week.",
        "Ama, {day} Dashain ma ghar aauchu, tika ko lagi ready basnu",
        "हजुरको बिजुली बिल रु {small} बाँकी छ, नजिकको काउन्टर वा एपबाट तिर्नुहोस्।",
        "Job interview confirmed for {day} at our {place} office. Bring your CV. No fee is charged.",
        "Congrats on the new job {name}! Party kahile?",
        "{bank}: Your account has been credited with Rs {amt} on {day}. Available balance can be checked in app.",
        "Dear customer, Rs {small} has been deducted for SMS banking charges. {bank}",
        "{bank}: Salary of Rs {amt} credited to your account. Thank you.",
        "{wallet}: Rs {amt} loaded from {bank} successfully.",
        "{wallet}: Your payment of Rs {small} to Daraz is successful.",
        "{telco}: Your balance is Rs {small}. Validity till next month.",
        "{telco}: 5GB bonus data added for 7 days with your recharge.",
        "{telco}: Your postpaid bill of Rs {small} is due on {day}. Pay through app or wallet.",
        "Your NEA bill of Rs {small} is due. Pay at counter or through {wallet}.",
        "Your {bank} credit card statement is ready. Minimum due Rs {small}.",
        "Your verification code for Daraz is {otp}. Do not share it with anyone.",
        "Facebook code {otp} is your login code. Don't share it.",
        "तपाईंको खातामा रु {amt} जम्मा भयो। {bank}",
        "{telco}: तपाईंको रिचार्ज रु {small} सफल भयो। धन्यवाद।",
        "Pathao ride complete. Fare Rs {small}. Thank you for riding.",
        "Ma {day} {place} jaadai chu, kei lyaunu parcha bhane bhana",
        "Dai, {day} ko bus ticket kati ma kinnu bhayo?",
        "Didi, Tihar ma kahile aaunuhuncha?",
        "Exam routine aayo, {day} bata suru huncha. Padhai suru gara",
        "{name}, pick up the kids from school at 3 today please",
        "Your package from Daraz is out for delivery {day}.",
        "College fee Rs {amt} payment received. Thank you, {name}.",
        "Thanks for the money {name}, I'll pay you back on {day}",
        "{name} ko bihe {day} cha, sabai aaunu hai",
        "भोलि बिहान ७ बजे मन्दिर जाने हो, तयार बस्नु",
        "{rel}, ma {place} pugera phone garchu, aile bus ma chu",
        "Mero naya number yo ho, save garnu hai. {name}",
        "{bank}: Your cheque of Rs {amt} has been cleared.",
        "Your loan EMI of Rs {small} from {bank} is due on {day}. Please keep balance in your account.",
        "Ncell: Dashain offer, 20GB at Rs {small}. Dial *17123# to buy.",
        "NTC: Unlimited calls pack activated. Thank you for choosing Nepal Telecom.",
        "{name} sir, assignment {day} submit garna milcha?",
        "Meeting link for {day}'s standup is in the team calendar.",
        "प्रिय ग्राहक, तपाईंको {bank} खाताबाट रु {small} झिकिएको छ।",
        "{wallet}: Cashback of Rs {small} added to your wallet for paying the bill.",
        "Hajur ko passport renew bhayo, {day} office bata linu hola.",
        "Bhancha ma aaja momo banako, aau na beluka",
        "Kasto cha {rel}? Dherai bhayo kura nabhako",
        "Lab report ready cha, {day} lina aaunus. {place} hospital",
        "Your Pathao OTP is {otp}. Do not share it.",
        "Department of Foreign Employment: your labour permit has been approved. Collect it at the office.",
    ],
}
COUNTS = {"safe": 1800, "wallet_kyc": 300, "lottery_prize": 280, "job_abroad": 280,
          "otp_bank": 320, "loan_app": 240, "romance_investment": 300, "impersonation": 320}
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def fill(template: str) -> str:
    out = template
    for key, values in FILL.items():
        while "{" + key + "}" in out:
            out = out.replace("{" + key + "}", random.choice(values), 1)
    return out


def noise(text: str) -> str:
    r = random.random()
    if r < 0.15:
        text = text.lower()
    elif r < 0.25:
        text = text.replace(",", "").replace(".", "")
    elif r < 0.3:
        text = re.sub(r"\s+", "  ", text)
    if random.random() < 0.1:
        text += random.choice([" 🙏", " !!", " 😊", " pls", " hai", " ok"])
    return text


def main():
    rows = []
    for label, n in COUNTS.items():
        for _ in range(n):
            i = random.randrange(len(T[label]))
            text = fill(T[label][i])
            if DEVANAGARI.search(text) and random.random() < 0.4:
                text = transliterate(text)
            rows.append((noise(text), label, f"{label}:{i}"))
    if COMMUNITY.exists():
        rows += [(r["text"], r["label"], "community") for r in csv.DictReader(COMMUNITY.open(encoding="utf-8"))]
    random.shuffle(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["text", "label", "template"])
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {OUT}")


if __name__ == "__main__":
    main()
