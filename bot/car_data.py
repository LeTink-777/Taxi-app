"""Car brands and models catalogue used for structured driver registration."""

CAR_BRANDS: list[str] = [
    "Toyota", "Honda", "Hyundai", "Kia", "Volkswagen",
    "BMW", "Mercedes", "Audi", "Skoda", "Renault",
    "Peugeot", "Nissan", "Mazda", "Mitsubishi", "Subaru",
    "Ford", "Chevrolet", "Lada", "Daewoo", "Geely",
    "Chery", "Haval", "BYD", "GAZ", "UAZ",
    "Lexus", "Volvo", "Porsche", "Land Rover", "Jeep",
]

CAR_MODELS: dict[str, list[str]] = {
    "Toyota":     ["Camry", "Corolla", "RAV4", "Land Cruiser", "Prius", "Yaris", "Highlander", "Fortuner"],
    "Honda":      ["Civic", "Accord", "CR-V", "HR-V", "Pilot", "Jazz", "Fit"],
    "Hyundai":    ["Solaris", "Tucson", "Santa Fe", "Creta", "Elantra", "i30", "Sonata"],
    "Kia":        ["Rio", "Sportage", "Sorento", "Ceed", "K5", "Stinger", "Carnival"],
    "Volkswagen": ["Polo", "Golf", "Passat", "Tiguan", "Touareg", "Jetta"],
    "BMW":        ["3 Series", "5 Series", "X5", "X3", "X6", "7 Series", "1 Series"],
    "Mercedes":   ["C-Class", "E-Class", "S-Class", "GLE", "GLC", "A-Class"],
    "Audi":       ["A4", "A6", "Q5", "Q7", "A3", "Q3", "A8"],
    "Skoda":      ["Octavia", "Superb", "Kodiaq", "Karoq", "Fabia", "Rapid"],
    "Renault":    ["Logan", "Sandero", "Duster", "Kaptur", "Megane", "Clio"],
    "Peugeot":    ["208", "308", "2008", "3008", "5008", "508"],
    "Nissan":     ["Almera", "X-Trail", "Qashqai", "Pathfinder", "Teana", "Juke"],
    "Mazda":      ["3", "6", "CX-5", "CX-30", "CX-9", "2"],
    "Mitsubishi": ["Outlander", "Eclipse Cross", "Pajero", "L200", "ASX"],
    "Subaru":     ["Outback", "Forester", "XV", "Impreza", "Legacy"],
    "Ford":       ["Focus", "Mondeo", "Explorer", "EcoSport", "Kuga", "F-150"],
    "Chevrolet":  ["Cruze", "Captiva", "Aveo", "Spark", "Trailblazer", "Equinox"],
    "Lada":       ["Vesta", "Granta", "Largus", "Niva", "XRAY", "Kalina", "Priora"],
    "Daewoo":     ["Nexia", "Matiz", "Gentra", "Lacetti", "Nubira"],
    "Geely":      ["Atlas", "Coolray", "Tugella", "Emgrand", "Okavango"],
    "Chery":      ["Tiggo 7", "Tiggo 8", "Tiggo 4", "Arrizo 5", "Arrizo 8"],
    "Haval":      ["F7", "Jolion", "H6", "H9", "F7x"],
    "BYD":        ["Han", "Tang", "Seal", "Atto 3", "Dolphin"],
    "GAZ":        ["Gazelle", "Gazelle Next", "Sobol", "Valdai"],
    "UAZ":        ["Patriot", "Hunter", "Pickup", "Profi"],
    "Lexus":      ["RX", "NX", "ES", "IS", "GX", "LX"],
    "Volvo":      ["XC90", "XC60", "S60", "V60", "XC40", "S90"],
    "Porsche":    ["Cayenne", "Macan", "Panamera", "911", "Taycan"],
    "Land Rover": ["Discovery", "Range Rover", "Defender", "Freelander"],
    "Jeep":       ["Grand Cherokee", "Wrangler", "Compass", "Renegade", "Cherokee"],
}


def find_brand_suggestion(text: str) -> str | None:
    """Return a known brand that exactly or partially matches *text* (case-insensitive).
    Returns None if no match found."""
    lower = text.lower().strip()
    for brand in CAR_BRANDS:
        if lower == brand.lower():
            return brand
    for brand in CAR_BRANDS:
        if lower in brand.lower() or brand.lower() in lower:
            return brand
    return None


def find_model_suggestion(brand: str, text: str) -> str | None:
    """Return a known model for *brand* that matches *text* (case-insensitive).
    Returns None if no match or brand is unknown."""
    models = CAR_MODELS.get(brand, [])
    lower = text.lower().strip()
    for model in models:
        if lower == model.lower():
            return model
    for model in models:
        if lower in model.lower() or model.lower() in lower:
            return model
    return None
