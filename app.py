import os
import re
import time
from flask import Flask, render_template, request, session, redirect, url_for
import requests

app = Flask(__name__)
app.secret_key = "super_secret_mama_shop_key"

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "1605532858")

CAKES = [
    {
        "id": "pistachio",
        "name": "Фисташка",
        "desc": "Хрустящий шоколадный корпус, воздушный фисташковый мусс из натуральной пасты, фисташковый бисквит и тающий фисташковый крем",
        "price": 300,
        "weight": "",
        "filling": "Фисташковый мусс, фисташковый бисквит, шоколадный корпус",
        "images": ["images/pistachio.jpg", "images/pistachio_cut.jpg"],
    },
    {
        "id": "mango",
        "name": "Манго",
        "desc": "Хрустящий шоколадный корпус, воздушный мусс и экзотический манговый конфитюр с кусочками спелого манго",
        "price": 250,
        "weight": "",
        "filling": "Воздушный мусс, манговый конфитюр с кусочками манго",
        "images": ["images/mango.jpg", "images/mango_cut.jpg"],
    },
    {
        "id": "raspberry",
        "name": "Малина",
        "desc": "Хрустящий шоколадный корпус, воздушный мусс и ароматный малиновый конфитюр с благородной кислинкой",
        "price": 250,
        "weight": "",
        "filling": "Воздушный мусс, малиновый конфитюр",
        "images": ["images/raspberry.jpg", "images/raspberry_cut.jpg"],
    },
    {
        "id": "banana",
        "name": "Банан",
        "desc": "Хрустящий шоколадный корпус, воздушный банановый мусс и карамель",
        "price": 150,
        "weight": "",
        "filling": "Банановый мусс, карамель",
        "images": ["images/banana.jpg", "images/banana_cut.jpg"],
    },
    {
        "id": "passion",
        "name": "Маракуйя",
        "desc": "Хрустящий шоколадный корпус, воздушный мусс и конфитюр с легкой кислинкой",
        "price": 250,
        "weight": "",
        "filling": "Воздушный мусс, конфитюр из маракуйи",
        "images": ["images/passion.jpg", "images/passion_cut.jpg"],
    },
    {
        "id": "coffee",
        "name": "Кофе",
        "desc": "Хрустящий шоколадный корпус, бархатистый классический и кофейный ганаши в сочетании с сочным шоколадным бисквитом",
        "price": 250,
        "weight": "",
        "filling": "Классический и кофейный ганаш, шоколадный бисквит",
        "images": ["images/coffee.jpg", "images/coffee_cut.jpg"],
    },
]

# Антиспам: IP -> время последнего заказа
LAST_ORDER = {}
ORDER_COOLDOWN = 60  # секунд между заказами с одного IP


def find_cake(cake_id):
    return next((c for c in CAKES if c["id"] == cake_id), None)


def get_cart():
    return session.get("cart", {})


def save_cart(cart):
    session["cart"] = cart


def cart_details():
    cart = get_cart()
    items = []
    total = 0
    for cake_id, qty in cart.items():
        cake = find_cake(cake_id)
        if cake and qty > 0:
            subtotal = cake["price"] * qty
            total += subtotal
            items.append({"cake": cake, "qty": qty, "subtotal": subtotal})
    return items, total


def send_order_notification(name, phone, items, total):
    lines = [
        "Новый заказ!",
        "",
        f"Клиент: {name}",
        f"Телефон: {phone}",
        "",
        "Состав заказа:",
    ]
    for it in items:
        lines.append(f"— {it['cake']['name']} × {it['qty']} = {it['subtotal']} руб.")
    lines.append("")
    lines.append(f"Итого: {total} руб.")

    message = "\n".join(lines)
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        response = requests.get(url, params={"chat_id": CHAT_ID, "text": message}, timeout=10)
        response.raise_for_status()
        print("Уведомление успешно отправлено!")
    except Exception as e:
        print(f"Ошибка отправки: {e}")


def make_captcha():
    a = int(time.time()) % 7 + 2
    b = int(time.time()) % 5 + 3
    return a, b, a + b


@app.route("/")
def index():
    cart = get_cart()
    cart_count = sum(cart.values())
    return render_template("index.html", cakes=CAKES, cart_count=cart_count)


@app.route("/cake/<cake_id>")
def cake_page(cake_id):
    cake = find_cake(cake_id)
    if not cake:
        return redirect(url_for("index"))
    cart = get_cart()
    cart_count = sum(cart.values())
    return render_template("cake.html", cake=cake, cart_count=cart_count)


@app.route("/add/<cake_id>", methods=["POST"])
def add_to_cart(cake_id):
    cake = find_cake(cake_id)
    if not cake:
        return redirect(url_for("index"))
    cart = get_cart()
    cart[cake_id] = cart.get(cake_id, 0) + 1
    save_cart(cart)
    return redirect(request.referrer or url_for("index"))


@app.route("/cart")
def cart_page():
    items, total = cart_details()
    cart_count = sum(get_cart().values())
    a, b, _ = make_captcha()
    session["captcha_answer"] = a + b
    return render_template("cart.html", items=items, total=total, cart_count=cart_count,
                           captcha_a=a, captcha_b=b)


@app.route("/cart/inc/<cake_id>", methods=["POST"])
def cart_inc(cake_id):
    cart = get_cart()
    if cake_id in cart:
        cart[cake_id] += 1
        save_cart(cart)
    return redirect(url_for("cart_page"))


@app.route("/cart/dec/<cake_id>", methods=["POST"])
def cart_dec(cake_id):
    cart = get_cart()
    if cake_id in cart:
        cart[cake_id] -= 1
        if cart[cake_id] <= 0:
            del cart[cake_id]
        save_cart(cart)
    return redirect(url_for("cart_page"))


@app.route("/cart/remove/<cake_id>", methods=["POST"])
def cart_remove(cake_id):
    cart = get_cart()
    cart.pop(cake_id, None)
    save_cart(cart)
    return redirect(url_for("cart_page"))


@app.route("/checkout", methods=["POST"])
def checkout():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    captcha = request.form.get("captcha", "").strip()
    items, total = cart_details()
    cart_count = sum(get_cart().values())

    if not items:
        return redirect(url_for("cart_page"))

    ip = request.remote_addr or "unknown"
    now = time.time()
    if ip in LAST_ORDER and now - LAST_ORDER[ip] < ORDER_COOLDOWN:
        a, b, _ = make_captcha()
        session["captcha_answer"] = a + b
        return render_template("cart.html", items=items, total=total, cart_count=cart_count,
                               captcha_a=a, captcha_b=b,
                               error="Слишком частый заказ. Попробуйте через минуту.")

    if not name or not phone:
        a, b, _ = make_captcha()
        session["captcha_answer"] = a + b
        return render_template("cart.html", items=items, total=total, cart_count=cart_count,
                               captcha_a=a, captcha_b=b, error="Укажите имя и телефон")

    if not re.match(r'^[\d\s\+\-\(\)]+$', phone):
        a, b, _ = make_captcha()
        session["captcha_answer"] = a + b
        return render_template("cart.html", items=items, total=total, cart_count=cart_count,
                               captcha_a=a, captcha_b=b, error="Телефон должен содержать только цифры")

    if not captcha.isdigit() or int(captcha) != session.get("captcha_answer"):
        a, b, _ = make_captcha()
        session["captcha_answer"] = a + b
        return render_template("cart.html", items=items, total=total, cart_count=cart_count,
                               captcha_a=a, captcha_b=b, error="Неверный ответ на проверочный вопрос")

    try:
        send_order_notification(name, phone, items, total)
        session["cart"] = {}
        LAST_ORDER[ip] = now
        return render_template("cart.html", items=[], total=0, cart_count=0, success=True)
    except Exception as e:
        a, b, _ = make_captcha()
        session["captcha_answer"] = a + b
        return render_template("cart.html", items=items, total=total, cart_count=cart_count,
                               captcha_a=a, captcha_b=b, error=str(e))


if __name__ == "__main__":
    app.run(debug=True)