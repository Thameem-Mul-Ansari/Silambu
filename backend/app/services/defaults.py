"""First-run values for settings, categories and lists. Officers can change all of these in the app."""
from datetime import date, timedelta

SETTINGS = {
    "scoring": dict(full_website=180, full_payment=60, medium=12, high=50, critical=75, min_confidence=60),
    "network": dict(min_clues=2, dna_match=0.75, harm_cost=3),
    "office": dict(unit="Cyber Crime Wing (demo)", address="Police Training Campus, Chennai", state="Tamil Nadu", ref_prefix="CCW/CP"),
}

_BNS = "Sections 66C and 66D of the Information Technology Act, 2000; Sections 318(4) and 319(2) of the Bharatiya Nyaya Sanhita, 2023"
_JUST = "The website {what} and collects money or personal details from the public by deception."


def _c(website_type, fraud_type, keywords, what, provisions=_BNS):
    return dict(website_type=website_type, fraud_type=fraud_type, keywords=keywords, justification=_JUST.format(what=what), provisions=provisions)


CATEGORIES = [
    _c("Fake government website", "Utility bill or government service scam", "electricity\npower board\ndisconnect\nbill officer\neb bill\nconsumer number\nமின்சார", "pretends to be a government or public utility service"),
    _c("Fake banking or financial website", "KYC and bank login fraud", "kyc\nnet banking\nmarudham bank\nyour account", "pretends to be a bank or financial company"),
    _c("Fake investment or trading website", "Investment and trading fraud", "invest\ntrading\ndouble your money\nreturns\nsebi\nshare\nமுதலீடு", "promises guaranteed profits on fake investments"),
    _c("Fake loan website", "Advance fee loan fraud", "loan\nprocessing fee\ncibil\ninstant loan\nகடன்", "offers fake loans to collect an advance fee"),
    _c("Fake job or recruitment website", "Job fraud", "job\nrecruitment\nwork from home\ntask\nsalary", "offers fake jobs to collect fees or personal details"),
    _c("Fake e-commerce or shopping website", "Online shopping fraud", "offer\nsale\norder\ndelivery\n% off\nmixer\nபொருள்", "takes orders and money without supplying goods"),
    _c("Fake customer care website", "Customer support fraud", "customer care\nhelpline\ntoll free\nrefund support", "pretends to be a customer support centre"),
    _c("Fake service provider website", "Courier and service fraud", "parcel\ncourier\ncustoms\ntracking\nபார்சல்", "pretends to be a courier or service company"),
    _c("Fake social media or login page", "Account takeover", "instagram login\nfacebook login\nverify your account", "copies a login page to steal accounts"),
    _c("Phishing website", "Phishing", "verify\nlogin\npassword\nupdate now", "copies a genuine site to steal login details"),
    _c("Impersonation website", "Impersonation", "official\nauthorised partner", "pretends to be a person or organisation it is not"),
    _c("Fake website", "Online fraud", "fake\nfraud", "presents false information as genuine"),
    _c("Malware or malicious download website", "Malware", "download apk\ninstall app\n.apk", "makes visitors install harmful software"),
    _c("Scam landing page", "Online fraud", "click here to claim\nlucky draw\nyou have won", "leads visitors into a scam"),
    _c("Gambling or betting website", "Illegal gambling", "bet\ncasino\nrummy\nodds", "offers unlawful online gambling", "Tamil Nadu Prohibition of Online Gambling and Regulation of Online Games Act, 2022"),
    _c("Illegal content website", "Illegal content", "", "hosts unlawful content"),
    _c("Fraudulent payment website", "Payment fraud", "payment page\ncollect request", "collects payments by deception"),
    _c("Cryptocurrency scam website", "Virtual asset fraud", "usdt\nbitcoin\ncrypto\nmining", "runs a fake cryptocurrency scheme"),
    _c("Other cyber fraud website", "Other cyber fraud", "", "is used for cyber fraud"),
    _c("Suspicious website - category undetermined", "Not yet known", "", "shows signs of fraud that need more checks"),
    dict(website_type="Genuine website", fraud_type="None", keywords="", justification="", provisions=""),
]
UNSURE = "Suspicious website - category undetermined"
GENUINE = "Genuine website"

_d = lambda n: date.today() - timedelta(days=n)  # noqa: E731
BLACKLISTS = [
    dict(name="Cyber Crime Wing internal list", reliability=95, entries=[
        ("kpb-bill-pay.example", "Fake electricity bill page", _d(9), "Blocking request sent earlier this month"),
        ("marudhambank-kyc.example", "Fake bank KYC page", _d(12), ""),
        ("pay.badgateway.example", "Unauthorised payment gateway", _d(60), "")]),
    dict(name="Partner bank fraud desk", reliability=70, entries=[
        ("velgrow-trade.example", "Customers reported losses", _d(15), ""), ("marudham-loan.example", "Fake loan offer", _d(20), "")]),
    dict(name="Community reports", reliability=35, entries=[
        ("pothigaistores-sale.test", "Buyer complaint", _d(8), ""), ("madurai-malli.example", "Late delivery complaint", _d(4), "")]),
]
DEMO_PASSWORD = "Silambu@2026"
DEMO_USERS = [
    ("officer@silambu.demo", "Tamilselvi A", "Sub Inspector", "officer"),
    ("supervisor@silambu.demo", "Ilango M", "Deputy Superintendent", "supervisor"),
    ("admin@silambu.demo", "Kavin R", "System Administrator", "admin"),
    ("viewer@silambu.demo", "Nila S", "Audit Officer", "viewer"),
]
