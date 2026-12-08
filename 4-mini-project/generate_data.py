import os
import random
from datetime import datetime, timedelta
import pandas as pd

os.makedirs("data", exist_ok=True)

modules = ["Login", "Cart", "Payments", "Search", "Profile"]
severities = ["Low", "Medium", "High", "Critical"]

# Base bug templates: (module, title, steps, severity)
base_bugs = [
    ("Login", "App crashes when clicking Sign In with empty password", "1. Open app\n2. Enter email\n3. Leave password blank\n4. Click Sign In", "High"),
    ("Login", "OTP verification email takes over 5 minutes to arrive", "1. Go to Login\n2. Click Login via OTP\n3. Check inbox", "Medium"),
    ("Login", "Google OAuth redirect shows 404 error on mobile", "1. Tap Continue with Google\n2. Select account\n3. Observe 404 page", "Critical"),
    ("Cart", "Promo code SAVE20 does not reduce total amount", "1. Add item to cart\n2. Enter SAVE20\n3. Click Apply", "High"),
    ("Cart", "Cart item count badge stays at 0 after adding product", "1. Open product page\n2. Click Add to Cart\n3. Check top-right icon", "Low"),
    ("Cart", "Removing last item leaves ghost shipping fee of $5", "1. Add 1 item\n2. Remove item\n3. Check subtotal", "Medium"),
    ("Payments", "UPI payment hangs on processing screen after approval", "1. Proceed to checkout\n2. Select UPI\n3. Approve in UPI app", "Critical"),
    ("Payments", "Credit card CVV field accepts 5 digits", "1. Go to card payment\n2. Type 12345 in CVV box", "Low"),
    ("Payments", "Double charge occurs if user taps Pay Now twice quickly", "1. Enter card details\n2. Double-tap Pay Now button", "Critical"),
    ("Search", "Search bar freezes when typing special characters like @#$", "1. Click search bar\n2. Type @#$%\n3. App becomes unresponsive", "High"),
    ("Search", "Filter by Price Low to High shows out-of-stock items first", "1. Search 'shoes'\n2. Sort by Price: Low to High", "Low"),
    ("Profile", "Profile picture upload fails for PNG files over 2MB", "1. Open Profile\n2. Upload 3MB PNG\n3. Error toast appears", "Medium"),
]

# Duplicate paraphrases (same module, slightly reworded title)
duplicates = [
    ("Login", "Crash on Sign In button click when password field is empty", "1. Launch login screen\n2. Input valid email only\n3. Press Sign In", "Critical"),
    ("Login", "Sign In crashes app if password is left blank", "1. Open login\n2. Leave password empty and submit", "High"),
    ("Cart", "Discount coupon SAVE20 fails to apply to cart total", "1. Go to Cart\n2. Apply code SAVE20\n3. Total remains unchanged", "Medium"),
    ("Cart", "SAVE20 coupon code not deducting discount in cart", "1. Add product\n2. Type SAVE20 in promo box", "High"),
    ("Payments", "UPI transaction stuck on loading spinner after bank approval", "1. Choose UPI at checkout\n2. Complete PIN on phone\n3. Web page hangs", "Critical"),
    ("Payments", "User billed twice when double clicking Pay Now", "1. Click Pay Now twice rapidly during checkout", "High"),
    ("Search", "Typing special characters @#$ freezes the search input", "1. Enter @#$ in search box", "Medium"),
    ("Profile", "Uploading PNG avatar larger than 2MB throws error", "1. Go to edit profile\n2. Select 2.5MB PNG image", "Low"),
]

# Mandatory Edge Cases:
# 1. Identical titles in DIFFERENT modules (must NEVER be merged!)
# 2. Bugs with empty/NaN steps
edge_cases = [
    ("Login", "Submit button becomes unresponsive on slow 3G network", "1. Throttle network to 3G\n2. Click Submit", "Medium"),
    ("Payments", "Submit button becomes unresponsive on slow 3G network", "1. Throttle network to 3G\n2. Click Submit", "High"),
    ("Cart", "Page reloads unexpectedly on refresh", "", "Low"),
    ("Profile", "Page reloads unexpectedly on refresh", None, "Low"),
    ("Search", "Timeout error after 30 seconds", "", "Medium"),
]

rows = []
start_date = datetime(2026, 11, 1)

# Combine exact templates + duplicates + edge cases, then pad to 105 rows
seed_pool = base_bugs + duplicates + edge_cases
for i in range(105):
    if i < len(seed_pool):
        mod, title, steps, sev = seed_pool[i]
    else:
        # Create realistic variations across modules
        mod = random.choice(modules)
        base_mod, base_title, base_steps, sev = random.choice(base_bugs)
        # Keep module consistent with the chosen template
        mod = base_mod
        suffix = random.choice(["on Android 14", "in dark mode", "after session timeout", "on iOS Safari", "for guest users"])
        title = f"{base_title} {suffix}"
        steps = base_steps if random.random() > 0.1 else ""  # 10% chance of blank steps

    rows.append({
        "bug_id": f"BUG-{1001 + i}",
        "module": mod,
        "reported_on": (start_date + timedelta(days=random.randint(0, 35))).strftime("%Y-%m-%d"),
        "title": title,
        "steps": steps,
        "reporter_severity": sev,
    })

df = pd.DataFrame(rows)
df.to_csv("data/bug_reports.csv", index=False)
print(f"Generated {len(df)} rows in data/bug_reports.csv successfully!")