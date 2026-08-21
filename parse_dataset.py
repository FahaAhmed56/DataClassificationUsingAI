import re, subprocess, pandas as pd

PDF = "/mnt/user-data/uploads/Dataset_for_Data_Analytics_-_Google_Sheets.pdf"

# 1. Pull layout-preserved text from all pages
txt = subprocess.run(
    ["pdftotext", "-layout", PDF, "-"],
    capture_output=True, text=True
).stdout

PRODUCTS  = ["Monitor", "Phone", "Tablet", "Chair", "Printer", "Laptop", "Desk"]
STATUSES  = ["Shipped", "Delivered", "Returned", "Pending", "Cancelled"]
COUPONS   = ["SAVE10", "FREESHIP", "WINTER15"]
REFERRALS = ["Instagram", "Referral", "Email", "Facebook", "Google"]

# Anchored row pattern: CustomerID ... TRK tracking ... rest
row_re = re.compile(
    r"C(?P<cust>\d{5})\s+"
    r"(?P<product>" + "|".join(PRODUCTS) + r")\s+"
    r"(?P<qty>\d+)\s+"
    r"(?P<price>\d+\.?\d*)\s+"
    r"(?P<addr>\d+)\s+Main\s*"
    r"(?P<paystatus>.*?)\s*"
    r"TRK(?P<track>\d+)\s+"
    r"(?P<cart>\d+)\s*"
    r"(?P<rest>.*)$"
)

def parse_paystatus(s):
    """'Debit CardShipped' -> ('Debit Card','Shipped'); 'Credit Car Cancelled' -> ('Credit Card','Cancelled')"""
    status = "Unknown"
    for st in STATUSES:
        if s.replace(" ", "").endswith(st):
            status = st
            s = re.sub(re.escape(st) + r"\s*$", "", s.replace(st, st))  # strip status text
            # remove the status wherever it sits at the end
            s = s[: s.rfind(st)] if st in s else s
            break
    pay = s.strip()
    pay = pay.replace("Credit Car", "Credit Card").replace("Credit Cardd", "Credit Card")
    pay = pay.replace("Debit Card", "Debit Card").strip()
    if pay in ("", "Main"):
        pay = "Unknown"
    return pay, status

rows = []
for line in txt.splitlines():
    m = row_re.search(line)
    if not m:
        continue
    pay, status = parse_paystatus(m.group("paystatus"))
    rest = m.group("rest")
    coupon   = next((c for c in COUPONS   if c in rest), "None")
    referral = next((r for r in REFERRALS if r in rest), "None")
    floats   = re.findall(r"\d+\.?\d*", rest)
    total    = float(floats[-1]) if floats else None
    rows.append({
        "CustomerID":    "C" + m.group("cust"),
        "Product":       m.group("product"),
        "Quantity":      int(m.group("qty")),
        "UnitPrice":     float(m.group("price")),
        "PaymentMethod": pay,
        "OrderStatus":   status,
        "ItemsInCart":   int(m.group("cart")),
        "CouponCode":    coupon,
        "ReferralSource":referral,
        "TotalPrice":    total,
    })

df = pd.DataFrame(rows)
print("Parsed rows:", len(df))
print("\nOrderStatus distribution:")
print(df["OrderStatus"].value_counts().to_string())
print("\nPaymentMethod values:", sorted(df["PaymentMethod"].unique()))
print("Product values     :", sorted(df["Product"].unique()))
print("Coupon values      :", sorted(df["CouponCode"].unique()))
print("Referral values    :", sorted(df["ReferralSource"].unique()))
print("\nAny nulls?\n", df.isnull().sum().to_string() if hasattr(df,'isnull') else "")
print("\nPreview:")
print(df.head(8).to_string(index=False))

# sanity: TotalPrice ~ Quantity * UnitPrice ?
chk = (df["TotalPrice"] - df["Quantity"] * df["UnitPrice"]).abs()
print(f"\nRows where TotalPrice == Qty*UnitPrice (±0.5): {(chk < 0.5).sum()} / {len(df)}")

df.to_csv("/home/claude/ecommerce_clean.csv", index=False)
print("\nSaved: ecommerce_clean.csv")
