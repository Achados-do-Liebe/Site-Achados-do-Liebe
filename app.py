from flask import Flask, request, jsonify, redirect, send_from_directory
from flask_cors import CORS
import json
import os
import uuid
from datetime import datetime


# ─────────────────────────────────────────────
# FUNÇÕES AUXILIARES
# ─────────────────────────────────────────────

def load_json(filename):
    path = os.path.join("data", filename)
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(filename, data):
    path = os.path.join("data", filename)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def find_by_id(collection, item_id):
    return next((item for item in collection if str(item.get("id")) == str(item_id)), None)


def now_iso():
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def paginate(data, page, per_page):
    page = max(1, int(page))
    per_page = max(1, min(100, int(per_page)))
    total = len(data)
    start = (page - 1) * per_page
    end = start + per_page
    return {
        "items": data[start:end],
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": (total + per_page - 1) // per_page,
    }


def build_affiliate_url(base_url, affiliate_tag=None):
    """Monta a URL de afiliado com tag caso exista."""
    if not affiliate_tag:
        settings = load_json("settings.json")
        affiliate_tag = settings.get("affiliate_tag", "")
    if affiliate_tag and "?" in base_url:
        return f"{base_url}&af={affiliate_tag}"
    elif affiliate_tag:
        return f"{base_url}?af={affiliate_tag}"
    return base_url


def register_click(product_id, store, user_ip, user_agent):
    """Registra um clique no produto para analytics."""
    clicks = load_json("clicks.json")
    analytics = load_json("analytics.json")

    click = {
        "id": str(uuid.uuid4()),
        "product_id": product_id,
        "store": store,
        "ip": user_ip,
        "user_agent": user_agent,
        "timestamp": now_iso(),
    }
    clicks.append(click)
    save_json("clicks.json", clicks)

    # Atualiza contagem no analytics
    today = datetime.utcnow().strftime("%Y-%m-%d")
    day_entry = next((e for e in analytics if e.get("date") == today), None)
    if day_entry:
        day_entry["clicks"] = day_entry.get("clicks", 0) + 1
        stores = day_entry.setdefault("stores", {})
        stores[store] = stores.get(store, 0) + 1
    else:
        analytics.append({
            "date": today,
            "clicks": 1,
            "stores": {store: 1},
            "views": 0,
        })
    save_json("analytics.json", analytics)


def get_admin(admin_id, token):
    """Verifica se o admin existe e o token bate (simples, sem JWT)."""
    admins = load_json("admins.json")
    admin = find_by_id(admins, admin_id)
    if not admin:
        return None
    if admin.get("token") != token:
        return None
    return admin


# ─────────────────────────────────────────────
# APP E CORS
# ─────────────────────────────────────────────

app = Flask(__name__)
CORS(app)


# ─────────────────────────────────────────────
# ROTAS: PRODUTOS
# ─────────────────────────────────────────────

@app.route("/products", methods=["GET"])
def get_products():
    products = load_json("products.json")

    category = request.args.get("category")
    store = request.args.get("store")         # shopee | shein
    search = request.args.get("search", "").lower()
    sort = request.args.get("sort", "newest") # newest | price_asc | price_desc | popular
    page = request.args.get("page", 1)
    per_page = request.args.get("per_page", 20)

    if category:
        products = [p for p in products if str(p.get("category_id")) == str(category)]
    if store:
        products = [p for p in products if p.get("store", "").lower() == store.lower()]
    if search:
        products = [
            p for p in products
            if search in p.get("name", "").lower() or search in p.get("description", "").lower()
        ]

    sort_map = {
        "newest": lambda p: p.get("created_at", ""),
        "price_asc": lambda p: p.get("price", 0),
        "price_desc": lambda p: -p.get("price", 0),
        "popular": lambda p: -p.get("clicks", 0),
    }
    products.sort(key=sort_map.get(sort, sort_map["newest"]), reverse=(sort == "newest"))

    return jsonify(paginate(products, page, per_page))


@app.route("/products/<product_id>", methods=["GET"])
def get_product(product_id):
    products = load_json("products.json")
    product = find_by_id(products, product_id)
    if not product:
        return jsonify({"error": "Produto não encontrado"}), 404
    return jsonify(product)


@app.route("/products", methods=["POST"])
def create_product():
    data = request.get_json()
    required = ["name", "price", "store", "affiliate_url", "category_id"]
    for field in required:
        if field not in data:
            return jsonify({"error": f"Campo obrigatório ausente: {field}"}), 400

    products = load_json("products.json")
    product = {
        "id": str(uuid.uuid4()),
        "name": data["name"],
        "description": data.get("description", ""),
        "price": float(data["price"]),
        "original_price": float(data.get("original_price", data["price"])),
        "discount_percent": data.get("discount_percent", 0),
        "store": data["store"].lower(),
        "affiliate_url": data["affiliate_url"],
        "image_url": data.get("image_url", ""),
        "images": data.get("images", []),
        "category_id": data["category_id"],
        "tags": data.get("tags", []),
        "clicks": 0,
        "active": data.get("active", True),
        "is_viral": data.get("is_viral", False),
        "is_trending": data.get("is_trending", False),
        "created_at": now_iso(),
        "updated_at": now_iso(),
    }
    products.append(product)
    save_json("products.json", products)
    return jsonify(product), 201


@app.route("/products/<product_id>", methods=["PUT"])
def update_product(product_id):
    products = load_json("products.json")
    product = find_by_id(products, product_id)
    if not product:
        return jsonify({"error": "Produto não encontrado"}), 404

    data = request.get_json()
    updatable = [
        "name", "description", "price", "original_price", "discount_percent",
        "store", "affiliate_url", "image_url", "images", "category_id",
        "tags", "active", "is_viral", "is_trending",
    ]
    for field in updatable:
        if field in data:
            product[field] = data[field]
    product["updated_at"] = now_iso()

    save_json("products.json", products)
    return jsonify(product)


@app.route("/products/<product_id>", methods=["DELETE"])
def delete_product(product_id):
    products = load_json("products.json")
    product = find_by_id(products, product_id)
    if not product:
        return jsonify({"error": "Produto não encontrado"}), 404

    products = [p for p in products if str(p.get("id")) != str(product_id)]
    save_json("products.json", products)
    return jsonify({"message": "Produto removido com sucesso"})


# ─────────────────────────────────────────────
# ROTAS: REDIRECT DE AFILIADO (rota principal do site)
# ─────────────────────────────────────────────

@app.route("/go/<product_id>", methods=["GET"])
def affiliate_redirect(product_id):
    """
    Rota que o frontend chama quando o usuário clica em
    'Ver na Shopee' ou 'Ver na Shein'. Registra o clique
    e redireciona para o link de afiliado.
    """
    products = load_json("products.json")
    product = find_by_id(products, product_id)
    if not product:
        return jsonify({"error": "Produto não encontrado"}), 404

    # Contabiliza o clique no produto
    product["clicks"] = product.get("clicks", 0) + 1
    save_json("products.json", products)

    # Registra no histórico de cliques e analytics
    register_click(
        product_id=product_id,
        store=product.get("store", "unknown"),
        user_ip=request.remote_addr,
        user_agent=request.headers.get("User-Agent", ""),
    )

    final_url = build_affiliate_url(product["affiliate_url"])
    return redirect(final_url, code=302)


@app.route("/go/<product_id>/url", methods=["GET"])
def get_affiliate_url(product_id):
    """Retorna a URL de afiliado sem redirecionar (para o frontend montar o botão)."""
    products = load_json("products.json")
    product = find_by_id(products, product_id)
    if not product:
        return jsonify({"error": "Produto não encontrado"}), 404

    final_url = build_affiliate_url(product["affiliate_url"])
    return jsonify({
        "product_id": product_id,
        "store": product.get("store"),
        "url": final_url,
    })


# ─────────────────────────────────────────────
# ROTAS: CATEGORIAS
# ─────────────────────────────────────────────

@app.route("/categories", methods=["GET"])
def get_categories():
    categories = load_json("categories.json")
    return jsonify(categories)


@app.route("/categories/<category_id>", methods=["GET"])
def get_category(category_id):
    categories = load_json("categories.json")
    category = find_by_id(categories, category_id)
    if not category:
        return jsonify({"error": "Categoria não encontrada"}), 404
    return jsonify(category)


@app.route("/categories", methods=["POST"])
def create_category():
    data = request.get_json()
    if not data.get("name"):
        return jsonify({"error": "Nome da categoria é obrigatório"}), 400

    categories = load_json("categories.json")
    category = {
        "id": str(uuid.uuid4()),
        "name": data["name"],
        "slug": data.get("slug", data["name"].lower().replace(" ", "-")),
        "icon": data.get("icon", ""),
        "image_url": data.get("image_url", ""),
        "active": data.get("active", True),
        "created_at": now_iso(),
    }
    categories.append(category)
    save_json("categories.json", categories)
    return jsonify(category), 201


@app.route("/categories/<category_id>", methods=["PUT"])
def update_category(category_id):
    categories = load_json("categories.json")
    category = find_by_id(categories, category_id)
    if not category:
        return jsonify({"error": "Categoria não encontrada"}), 404

    data = request.get_json()
    for field in ["name", "slug", "icon", "image_url", "active"]:
        if field in data:
            category[field] = data[field]

    save_json("categories.json", categories)
    return jsonify(category)


@app.route("/categories/<category_id>", methods=["DELETE"])
def delete_category(category_id):
    categories = load_json("categories.json")
    category = find_by_id(categories, category_id)
    if not category:
        return jsonify({"error": "Categoria não encontrada"}), 404

    categories = [c for c in categories if str(c.get("id")) != str(category_id)]
    save_json("categories.json", categories)
    return jsonify({"message": "Categoria removida com sucesso"})


# ─────────────────────────────────────────────
# ROTAS: BANNERS
# ─────────────────────────────────────────────

@app.route("/banners", methods=["GET"])
def get_banners():
    banners = load_json("banners.json")
    active_only = request.args.get("active", "false").lower() == "true"
    if active_only:
        banners = [b for b in banners if b.get("active", True)]
    return jsonify(banners)


@app.route("/banners/<banner_id>", methods=["GET"])
def get_banner(banner_id):
    banners = load_json("banners.json")
    banner = find_by_id(banners, banner_id)
    if not banner:
        return jsonify({"error": "Banner não encontrado"}), 404
    return jsonify(banner)


@app.route("/banners", methods=["POST"])
def create_banner():
    data = request.get_json()
    if not data.get("image_url"):
        return jsonify({"error": "image_url é obrigatório"}), 400

    banners = load_json("banners.json")
    banner = {
        "id": str(uuid.uuid4()),
        "title": data.get("title", ""),
        "image_url": data["image_url"],
        "link_url": data.get("link_url", ""),
        "position": data.get("position", len(banners)),
        "active": data.get("active", True),
        "created_at": now_iso(),
    }
    banners.append(banner)
    save_json("banners.json", banners)
    return jsonify(banner), 201


@app.route("/banners/<banner_id>", methods=["PUT"])
def update_banner(banner_id):
    banners = load_json("banners.json")
    banner = find_by_id(banners, banner_id)
    if not banner:
        return jsonify({"error": "Banner não encontrado"}), 404

    data = request.get_json()
    for field in ["title", "image_url", "link_url", "position", "active"]:
        if field in data:
            banner[field] = data[field]

    save_json("banners.json", banners)
    return jsonify(banner)


@app.route("/banners/<banner_id>", methods=["DELETE"])
def delete_banner(banner_id):
    banners = load_json("banners.json")
    banner = find_by_id(banners, banner_id)
    if not banner:
        return jsonify({"error": "Banner não encontrado"}), 404

    banners = [b for b in banners if str(b.get("id")) != str(banner_id)]
    save_json("banners.json", banners)
    return jsonify({"message": "Banner removido com sucesso"})


# ─────────────────────────────────────────────
# ROTAS: VIRAL E TRENDING
# ─────────────────────────────────────────────

@app.route("/viral", methods=["GET"])
def get_viral():
    viral = load_json("viral.json")
    products = load_json("products.json")
    viral_ids = [str(v.get("product_id")) for v in viral if v.get("active", True)]
    viral_products = [p for p in products if str(p.get("id")) in viral_ids and p.get("active", True)]
    return jsonify(viral_products)


@app.route("/trending", methods=["GET"])
def get_trending():
    trending = load_json("trending.json")
    products = load_json("products.json")
    trending_ids = [str(t.get("product_id")) for t in trending if t.get("active", True)]
    trending_products = [p for p in products if str(p.get("id")) in trending_ids and p.get("active", True)]
    return jsonify(trending_products)


@app.route("/viral", methods=["POST"])
def add_viral():
    data = request.get_json()
    if not data.get("product_id"):
        return jsonify({"error": "product_id é obrigatório"}), 400

    viral = load_json("viral.json")
    entry = {
        "id": str(uuid.uuid4()),
        "product_id": data["product_id"],
        "active": data.get("active", True),
        "added_at": now_iso(),
    }
    viral.append(entry)
    save_json("viral.json", viral)
    return jsonify(entry), 201


@app.route("/trending", methods=["POST"])
def add_trending():
    data = request.get_json()
    if not data.get("product_id"):
        return jsonify({"error": "product_id é obrigatório"}), 400

    trending = load_json("trending.json")
    entry = {
        "id": str(uuid.uuid4()),
        "product_id": data["product_id"],
        "active": data.get("active", True),
        "added_at": now_iso(),
    }
    trending.append(entry)
    save_json("trending.json", trending)
    return jsonify(entry), 201


@app.route("/viral/<entry_id>", methods=["DELETE"])
def remove_viral(entry_id):
    viral = load_json("viral.json")
    viral = [v for v in viral if str(v.get("id")) != str(entry_id)]
    save_json("viral.json", viral)
    return jsonify({"message": "Removido dos virais"})


@app.route("/trending/<entry_id>", methods=["DELETE"])
def remove_trending(entry_id):
    trending = load_json("trending.json")
    trending = [t for t in trending if str(t.get("id")) != str(entry_id)]
    save_json("trending.json", trending)
    return jsonify({"message": "Removido dos trending"})


# ─────────────────────────────────────────────
# ROTAS: ANALYTICS E CLICKS
# ─────────────────────────────────────────────

@app.route("/analytics", methods=["GET"])
def get_analytics():
    analytics = load_json("analytics.json")
    start = request.args.get("start")
    end = request.args.get("end")

    if start:
        analytics = [a for a in analytics if a.get("date", "") >= start]
    if end:
        analytics = [a for a in analytics if a.get("date", "") <= end]

    return jsonify(analytics)


@app.route("/analytics/summary", methods=["GET"])
def get_analytics_summary():
    analytics = load_json("analytics.json")
    clicks = load_json("clicks.json")
    products = load_json("products.json")

    total_clicks = sum(a.get("clicks", 0) for a in analytics)
    total_views = sum(a.get("views", 0) for a in analytics)

    # Top 5 produtos mais clicados
    products_sorted = sorted(products, key=lambda p: p.get("clicks", 0), reverse=True)
    top_products = [
        {"id": p["id"], "name": p["name"], "store": p.get("store"), "clicks": p.get("clicks", 0)}
        for p in products_sorted[:5]
    ]

    # Cliques por loja
    store_clicks = {}
    for c in clicks:
        store = c.get("store", "unknown")
        store_clicks[store] = store_clicks.get(store, 0) + 1

    return jsonify({
        "total_clicks": total_clicks,
        "total_views": total_views,
        "top_products": top_products,
        "clicks_by_store": store_clicks,
        "total_products": len(products),
    })


@app.route("/clicks", methods=["GET"])
def get_clicks():
    clicks = load_json("clicks.json")
    product_id = request.args.get("product_id")
    store = request.args.get("store")
    page = request.args.get("page", 1)
    per_page = request.args.get("per_page", 50)

    if product_id:
        clicks = [c for c in clicks if str(c.get("product_id")) == str(product_id)]
    if store:
        clicks = [c for c in clicks if c.get("store", "").lower() == store.lower()]

    # Ordena do mais recente
    clicks.sort(key=lambda c: c.get("timestamp", ""), reverse=True)
    return jsonify(paginate(clicks, page, per_page))


# ─────────────────────────────────────────────
# ROTAS: LOJAS (STORES)
# ─────────────────────────────────────────────

@app.route("/stores", methods=["GET"])
def get_stores():
    stores = load_json("stores.json")
    return jsonify(stores)


@app.route("/stores/<store_id>", methods=["GET"])
def get_store(store_id):
    stores = load_json("stores.json")
    store = find_by_id(stores, store_id)
    if not store:
        return jsonify({"error": "Loja não encontrada"}), 404
    return jsonify(store)


@app.route("/stores", methods=["POST"])
def create_store():
    data = request.get_json()
    if not data.get("name") or not data.get("slug"):
        return jsonify({"error": "name e slug são obrigatórios"}), 400

    stores = load_json("stores.json")
    store = {
        "id": str(uuid.uuid4()),
        "name": data["name"],
        "slug": data["slug"],
        "logo_url": data.get("logo_url", ""),
        "base_url": data.get("base_url", ""),
        "active": data.get("active", True),
        "created_at": now_iso(),
    }
    stores.append(store)
    save_json("stores.json", stores)
    return jsonify(store), 201


@app.route("/stores/<store_id>", methods=["PUT"])
def update_store(store_id):
    stores = load_json("stores.json")
    store = find_by_id(stores, store_id)
    if not store:
        return jsonify({"error": "Loja não encontrada"}), 404

    data = request.get_json()
    for field in ["name", "slug", "logo_url", "base_url", "active"]:
        if field in data:
            store[field] = data[field]

    save_json("stores.json", stores)
    return jsonify(store)


@app.route("/stores/<store_id>", methods=["DELETE"])
def delete_store(store_id):
    stores = load_json("stores.json")
    store = find_by_id(stores, store_id)
    if not store:
        return jsonify({"error": "Loja não encontrada"}), 404

    stores = [s for s in stores if str(s.get("id")) != str(store_id)]
    save_json("stores.json", stores)
    return jsonify({"message": "Loja removida com sucesso"})


# ─────────────────────────────────────────────
# ROTAS: FAVORITOS
# ─────────────────────────────────────────────

@app.route("/favorites", methods=["GET"])
def get_favorites():
    user_id = request.args.get("user_id")
    favorites = load_json("favorites.json")
    products = load_json("products.json")

    if user_id:
        user_favs = [f for f in favorites if str(f.get("user_id")) == str(user_id)]
    else:
        user_favs = favorites

    fav_ids = [str(f.get("product_id")) for f in user_favs]
    fav_products = [p for p in products if str(p.get("id")) in fav_ids]
    return jsonify(fav_products)


@app.route("/favorites", methods=["POST"])
def add_favorite():
    data = request.get_json()
    if not data.get("user_id") or not data.get("product_id"):
        return jsonify({"error": "user_id e product_id são obrigatórios"}), 400

    favorites = load_json("favorites.json")

    # Evita duplicata
    exists = any(
        str(f.get("user_id")) == str(data["user_id"]) and
        str(f.get("product_id")) == str(data["product_id"])
        for f in favorites
    )
    if exists:
        return jsonify({"message": "Já está nos favoritos"}), 200

    fav = {
        "id": str(uuid.uuid4()),
        "user_id": data["user_id"],
        "product_id": data["product_id"],
        "added_at": now_iso(),
    }
    favorites.append(fav)
    save_json("favorites.json", favorites)
    return jsonify(fav), 201


@app.route("/favorites/<favorite_id>", methods=["DELETE"])
def remove_favorite(favorite_id):
    favorites = load_json("favorites.json")
    favorites = [f for f in favorites if str(f.get("id")) != str(favorite_id)]
    save_json("favorites.json", favorites)
    return jsonify({"message": "Removido dos favoritos"})


# ─────────────────────────────────────────────
# ROTAS: USUÁRIOS
# ─────────────────────────────────────────────

@app.route("/users", methods=["GET"])
def get_users():
    users = load_json("users.json")
    # Não retorna senhas
    safe_users = [{k: v for k, v in u.items() if k != "password"} for u in users]
    return jsonify(safe_users)


@app.route("/users/<user_id>", methods=["GET"])
def get_user(user_id):
    users = load_json("users.json")
    user = find_by_id(users, user_id)
    if not user:
        return jsonify({"error": "Usuário não encontrado"}), 404
    safe = {k: v for k, v in user.items() if k != "password"}
    return jsonify(safe)


@app.route("/users", methods=["POST"])
def create_user():
    data = request.get_json()
    if not data.get("email"):
        return jsonify({"error": "email é obrigatório"}), 400

    users = load_json("users.json")
    if any(u.get("email") == data["email"] for u in users):
        return jsonify({"error": "E-mail já cadastrado"}), 409

    user = {
        "id": str(uuid.uuid4()),
        "name": data.get("name", ""),
        "email": data["email"],
        "password": data.get("password", ""),  # Em produção: usar hash
        "created_at": now_iso(),
    }
    users.append(user)
    save_json("users.json", users)

    safe = {k: v for k, v in user.items() if k != "password"}
    return jsonify(safe), 201


@app.route("/users/<user_id>", methods=["PUT"])
def update_user(user_id):
    users = load_json("users.json")
    user = find_by_id(users, user_id)
    if not user:
        return jsonify({"error": "Usuário não encontrado"}), 404

    data = request.get_json()
    for field in ["name", "email", "password"]:
        if field in data:
            user[field] = data[field]

    save_json("users.json", users)
    safe = {k: v for k, v in user.items() if k != "password"}
    return jsonify(safe)


@app.route("/users/<user_id>", methods=["DELETE"])
def delete_user(user_id):
    users = load_json("users.json")
    user = find_by_id(users, user_id)
    if not user:
        return jsonify({"error": "Usuário não encontrado"}), 404

    users = [u for u in users if str(u.get("id")) != str(user_id)]
    save_json("users.json", users)
    return jsonify({"message": "Usuário removido com sucesso"})


# ─────────────────────────────────────────────
# ROTAS: ADMINS
# ─────────────────────────────────────────────

@app.route("/admins", methods=["GET"])
def get_admins():
    admins = load_json("admins.json")
    safe = [{k: v for k, v in a.items() if k not in ("password", "token")} for a in admins]
    return jsonify(safe)


@app.route("/admins", methods=["POST"])
def create_admin():
    data = request.get_json()
    if not data.get("email") or not data.get("password"):
        return jsonify({"error": "email e password são obrigatórios"}), 400

    admins = load_json("admins.json")
    admin = {
        "id": str(uuid.uuid4()),
        "name": data.get("name", ""),
        "email": data["email"],
        "password": data["password"],  # Em produção: usar hash
        "token": str(uuid.uuid4()),
        "created_at": now_iso(),
    }
    admins.append(admin)
    save_json("admins.json", admins)

    safe = {k: v for k, v in admin.items() if k != "password"}
    return jsonify(safe), 201


@app.route("/admins/<admin_id>", methods=["DELETE"])
def delete_admin(admin_id):
    admins = load_json("admins.json")
    admin = find_by_id(admins, admin_id)
    if not admin:
        return jsonify({"error": "Admin não encontrado"}), 404

    admins = [a for a in admins if str(a.get("id")) != str(admin_id)]
    save_json("admins.json", admins)
    return jsonify({"message": "Admin removido"})


# ─────────────────────────────────────────────
# ROTAS: SETTINGS
# ─────────────────────────────────────────────

@app.route("/settings", methods=["GET"])
def get_settings():
    settings = load_json("settings.json")
    return jsonify(settings)


@app.route("/settings", methods=["PUT"])
def update_settings():
    data = request.get_json()
    settings = load_json("settings.json")

    updatable = [
        "site_name", "site_description", "affiliate_tag",
        "shopee_affiliate_tag", "shein_affiliate_tag",
        "contact_email", "social_links", "mascot_name",
        "theme_color", "banner_autoplay", "products_per_page",
    ]
    for field in updatable:
        if field in data:
            settings[field] = data[field]

    settings["updated_at"] = now_iso()
    save_json("settings.json", settings)
    return jsonify(settings)


# ─────────────────────────────────────────────
# ERRO GENÉRICO
# ─────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Rota não encontrada"}), 404


@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Método não permitido"}), 405


if __name__ == "__main__":
    os.makedirs("data", exist_ok=True)
    app.run(debug=True, port=5000)


# ─────────────────────────────────────────────
# SERVE FRONTEND
# ─────────────────────────────────────────────

@app.route("/", methods=["GET"])
def serve_index():
    return send_from_directory(".", "index.html")
