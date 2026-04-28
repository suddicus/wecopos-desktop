TRANSLATIONS = {
    "en": {
        "login": "Login",
        "logout": "Logout",
        "email": "Email",
        "password": "Password",
        "dashboard": "Dashboard",
        "sales": "Sales",
        "products": "Products",
        "stock": "Stock",
        "customers": "Customers",
        "debts": "Debts",
        "new_sale": "New Sale",
        "cancel": "Cancel",
        "save": "Save",
        "search": "Search",
        "total": "Total",
        "paid": "Amount Paid",
        "balance": "Balance",
        "status": "Status",
        "date": "Date",
        "name": "Name",
        "role": "Role",
        "language": "Language",
        "invalid_credentials": "Invalid email or password.",
        "network_error": "Cannot connect to server.",
        "success": "Success",
        "error": "Error",
        "print_receipt": "Print Receipt",
        "quantity": "Quantity",
        "unit_price": "Unit Price",
        "amount": "Amount",
        "product": "Product",
        "category": "Category",
        "stock_level": "Stock Level",
        "unit": "Unit",
        "welcome": "Welcome",
        "total_sales": "Total Sales Today",
        "total_revenue": "Total Revenue Today",
        "low_stock": "Low Stock Alerts",
        "unsettled_debts": "Unsettled Debts",
    },
    "fr": {
        "login": "Connexion",
        "logout": "Déconnexion",
        "email": "Email",
        "password": "Mot de passe",
        "dashboard": "Tableau de bord",
        "sales": "Ventes",
        "products": "Produits",
        "stock": "Stock",
        "customers": "Clients",
        "debts": "Dettes",
        "new_sale": "Nouvelle Vente",
        "cancel": "Annuler",
        "save": "Enregistrer",
        "search": "Rechercher",
        "total": "Total",
        "paid": "Montant Payé",
        "balance": "Solde",
        "status": "Statut",
        "date": "Date",
        "name": "Nom",
        "role": "Rôle",
        "language": "Langue",
        "invalid_credentials": "Email ou mot de passe invalide.",
        "network_error": "Impossible de se connecter au serveur.",
        "success": "Succès",
        "error": "Erreur",
        "print_receipt": "Imprimer le Reçu",
        "quantity": "Quantité",
        "unit_price": "Prix Unitaire",
        "amount": "Montant",
        "product": "Produit",
        "category": "Catégorie",
        "stock_level": "Niveau de Stock",
        "unit": "Unité",
        "welcome": "Bienvenue",
        "total_sales": "Total Ventes Aujourd'hui",
        "total_revenue": "Revenu Total Aujourd'hui",
        "low_stock": "Alertes Stock Faible",
        "unsettled_debts": "Dettes Non Réglées",
    }
}

_lang = "en"


def set_language(lang: str):
    global _lang
    if lang in TRANSLATIONS:
        _lang = lang


def get_language() -> str:
    return _lang


def t(key: str) -> str:
    return TRANSLATIONS[_lang].get(key, key)