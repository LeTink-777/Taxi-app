from aiogram.fsm.state import State, StatesGroup


class ClientStates(StatesGroup):
    main_menu = State()
    # Language selection (onboarding, new users only)
    choosing_language = State()
    # Currency selection (onboarding, after language)
    choosing_currency = State()
    # City selection (onboarding + profile change)
    entering_city = State()
    choosing_city = State()
    # Phone collection
    entering_phone = State()
    entering_phone_manual = State()
    # Order flow
    entering_point_a = State()
    choosing_address_a = State()
    entering_point_b = State()
    choosing_address_b = State()
    choosing_payment = State()
    confirming_order = State()
    waiting_for_driver = State()
    ride_in_progress = State()
    # In-ride messaging
    writing_to_driver = State()
    # Issue reporting
    reporting_issue = State()
    entering_issue_text = State()
    # History / profile
    viewing_history = State()
    viewing_profile = State()


class InterCityStates(StatesGroup):
    choosing_city_from    = State()
    choosing_city_to      = State()
    entering_address_from = State()
    entering_address_to   = State()
    choosing_date         = State()
    choosing_payment      = State()
    confirming            = State()


class DriverStates(StatesGroup):
    main_menu = State()
    # City selection (onboarding + menu change)
    entering_city = State()
    choosing_city = State()
    # Phone collection
    entering_phone = State()
    entering_phone_manual = State()
    # Car registration
    choosing_car_brand = State()
    choosing_car_model = State()
    registering_car_brand = State()   # manual brand text input
    registering_car_model = State()   # manual model text input
    registering_car_number = State()
    # Online/offline
    online_waiting = State()
    active_ride = State()
    # In-ride messaging
    writing_to_client = State()
    # Issue reporting
    reporting_issue = State()
    # SOS location request
    waiting_sos_location = State()
    # Settings
    entering_wallet = State()
    # History
    viewing_history = State()
