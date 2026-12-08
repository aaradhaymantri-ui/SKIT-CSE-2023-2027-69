"""Seed 10 categories, 100 levels, 1,100 questions, 32 badges, 52 challenges, and facts/tips."""
from gamification_models import Badge, Challenge, EcoFactTip
from models import db
from quiz_models import AnswerOption, Category, Level, QuizQuestion

CATEGORIES = [
    ("waste-management", "Waste Management", "Segregation, recycling, composting, and zero-waste habits.", "♻️"),
    ("climate-change", "Climate Change", "Greenhouse gases, carbon footprint, and climate mitigation.", "🌍"),
    ("water-conservation", "Water Conservation", "Rainwater harvesting, greywater reuse, and saving water.", "💧"),
    ("energy-saving", "Energy Saving", "LED efficiency, solar power, star ratings, and standby loads.", "⚡"),
    ("air-quality", "Air Quality", "AQI, urban smog, clean fuels, and indoor air protection.", "🌬️"),
    ("biodiversity", "Biodiversity", "Native species, pollinators, wetlands, and food webs.", "🌿"),
    ("sustainable-lifestyle", "Sustainable Lifestyle", "Reusable habits, local food, and mindful consumption.", "🛍️"),
    ("pollution-control", "Pollution Control", "River protection, plastic bans, noise and soil control.", "🛡️"),
    ("green-mobility", "Green Mobility", "Public transit, EVs, cycling lanes, and trip chaining.", "🚲"),
    ("circular-economy", "Circular Economy", "Repair, upcycling, reuse, and product life-cycle design.", "🔄"),
]

# Core question bank (6 distinct concepts per category = 60 base templates)
BASE_BANK = {
    "waste-management": [
        ("Which waste type belongs in the green bin?", "Organic kitchen waste", "Broken glass", "E-waste", "Paint cans", "a", "Green bins collect biodegradable wet and kitchen waste."),
        ("Which item should never be dumped into household drains?", "Cooking oil and chemicals", "Clean tap water", "Boiled water", "Rainwater", "a", "Oil and chemicals clog pipes and contaminate water bodies."),
        ("What does the 3R principle stand for?", "Reduce, Reuse, Recycle", "Read, Run, Rest", "Repair, Remove, Replace", "Return, Refund, Repeat", "a", "Reduce, Reuse, Recycle minimizes landfill waste."),
        ("Which household item can be composted at home?", "Fruit and vegetable peels", "Plastic bottles", "Aluminum foil", "Ceramic shards", "a", "Vegetable and fruit scraps decompose into nutrient-rich compost."),
        ("Why is segregated waste collection important?", "It improves recycling and composting quality", "It increases landfill volume", "It mixes hazardous items safely", "It stops garbage trucks", "a", "Separating wet, dry, and hazardous waste prevents contamination."),
        ("What is the safest way to handle old smartphones and batteries?", "Drop them at an authorized e-waste collection point", "Burn them outdoors", "Throw them in wet waste", "Flush them", "a", "E-waste contains toxic heavy metals that need specialized recycling."),
    ],
    "climate-change": [
        ("Which gas is a primary driver of human-caused global warming?", "Carbon dioxide (CO2)", "Nitrogen", "Argon", "Neon", "a", "CO2 from fossil fuels traps outgoing infrared heat."),
        ("What does a carbon footprint measure?", "Total greenhouse gases caused by an activity or person", "Footprint size in soil", "Daily walking distance", "Water pressure in pipes", "a", "Carbon footprint tracks CO2-equivalent emissions."),
        ("Which daily commute habit cuts transport emissions most for a 1 km trip?", "Walking or cycling", "Idling an SUV", "Taking a solo cab", "Using diesel generators", "a", "Active mobility produces zero tailpipe emissions."),
        ("Why do dense cities often feel hotter than nearby rural areas?", "Concrete surfaces and low tree cover create heat islands", "Cities are closer to the sun", "Rural areas have no air", "Oceans heat cities directly", "a", "Urban heat islands trap heat in asphalt and dark roofs."),
        ("What is the core goal of the Paris Climate Agreement?", "Limit global temperature rise well below 2°C", "Ban all rainfall", "Increase coal mining", "Remove ozone from the stratosphere", "a", "Countries pledged to cut emissions and build climate resilience."),
        ("How does reducing food waste help slow climate change?", "It avoids methane from rotting food and wasted farm energy", "It cools refrigerators directly", "It removes oxygen from soil", "It stops ocean tides", "a", "Landfilled food waste releases methane, a potent greenhouse gas."),
    ],
    "water-conservation": [
        ("How should you save water when brushing your teeth?", "Turn off the tap while brushing", "Run the tap full blast", "Use a garden hose", "Leave two taps open", "a", "Turning off the tap saves several liters every minute."),
        ("What is rainwater harvesting?", "Collecting and storing rainwater for reuse or recharge", "Draining rainwater into sewers", "Boiling seawater", "Pumping groundwater faster", "a", "Rainwater harvesting replenishes tanks and aquifers."),
        ("How can household greywater from laundry rinse or RO reject be reused?", "Watering non-edible garden plants or mopping floors", "Throwing it into storm drains", "Dumping in lakes with soap", "Drinking it unfiltered", "a", "Reusing greywater reduces freshwater demand."),
        ("Why should vehicles be washed with a bucket instead of an open hose?", "A bucket uses far less water for the same cleaning", "A hose cleans with zero water", "Buckets heat the water", "Hoses damage tires immediately", "a", "Open hoses waste hundreds of liters in minutes."),
        ("What is a watershed?", "An area of land draining rainfall into a shared river or lake", "A plastic water bottle", "A rooftop tank lid", "A desert sand dune", "a", "Protecting watersheds keeps streams and groundwater healthy."),
        ("Which fixture upgrade immediately cuts home tap flow without losing pressure?", "Low-flow faucet aerator", "Removing pipe valves", "Widening the nozzle", "Increasing pump voltage", "a", "Aerators mix air into the stream to reduce water flow."),
    ],
    "energy-saving": [
        ("Which household bulb uses the least electricity for the same brightness?", "LED bulb", "Incandescent bulb", "Halogen floodlight", "Kerosene lamp", "a", "LEDs use up to 80% less electricity than incandescent bulbs."),
        ("What is phantom (vampire) electrical load?", "Power drawn by plugged-in devices on standby", "Lightning strikes", "Solar panel reflection", "Wind turbine braking", "a", "Chargers and TVs on standby still consume power."),
        ("What is a key benefit of rooftop solar panels?", "Generating clean electricity from sunlight", "Consuming fossil diesel", "Increasing indoor smoke", "Raising grid losses", "a", "Solar PV reduces fossil fuel electricity demand."),
        ("Why is 24°C recommended as a default AC setting in India?", "It balances comfort while significantly saving electricity", "ACs freeze below 24°C", "It turns the AC into a heater", "It doubles power draw", "a", "Each degree higher saves roughly 6% AC electricity."),
        ("What does a BEE 5-star appliance rating indicate?", "Highest energy efficiency in its category", "Highest electricity bill", "No warranty", "Heaviest weight", "a", "More stars mean lower power consumption per unit of work."),
        ("Which habit cuts standby power waste overnight?", "Switching off power strips completely", "Leaving monitors on screensaver", "Keeping chargers plugged in", "Running empty dryers", "a", "Power strips cut phantom draw to zero."),
    ],
    "air-quality": [
        ("Which pollutant comes primarily from vehicle exhaust?", "Nitrogen oxides and fine particulates", "Pure oxygen", "Water vapor only", "Helium", "a", "Tailpipes emit NOx, CO, and particulate matter."),
        ("What does the Air Quality Index (AQI) communicate?", "How clean or polluted the air is and associated health risk", "Rainfall depth in mm", "Ocean salinity", "Soil nitrogen level", "a", "Higher AQI numbers mean worse air pollution."),
        ("Why does crop stubble burning worsen winter air quality?", "It releases dense smoke and PM2.5 trapped by cold air", "It removes dust from cities", "It adds ozone protection", "It increases monsoon rain", "a", "Winter inversions trap smoke close to the ground."),
        ("Which is a common source of indoor air pollution?", "Smoke from unvented cooking stoves or incense", "Indoor potted ferns", "Opened clean windows", "Ceramic tiles", "a", "Clean ventilation and clean cooking fuels protect indoor air."),
        ("How do urban trees help improve air quality?", "They trap particulate dust on leaves and absorb CO2", "They emit diesel fumes", "They block all wind permanently", "They create smog", "a", "Tree canopies cool streets and filter airborne dust."),
        ("When does ground-level smog typically worsen in northern cities?", "Calm, cold winter mornings with high emissions", "Heavy afternoon thunderstorms", "Strong coastal sea breezes", "Midnight snowfall", "a", "Low wind and temperature inversions trap pollutants."),
    ],
    "biodiversity": [
        ("What does a food web represent in an ecosystem?", "Interconnected feeding relationships among organisms", "A spider trap only", "A grocery delivery route", "Soil moisture chart", "a", "Food webs show how energy moves across species."),
        ("Why are pollinators such as bees critical to ecosystems and farming?", "They fertilize flowering plants and food crops", "They eat tree roots", "They pollute rivers", "They replace sunlight", "a", "Over 75% of flowering plants rely on animal pollinators."),
        ("What is habitat fragmentation?", "Breaking a large habitat into small isolated patches", "Planting native corridors", "Restoring forest lakes", "Composting leaf litter", "a", "Roads and clearing split wildlife populations."),
        ("Why are native trees preferred for city planting?", "They support local birds/insects and need less water", "They invade wetlands", "They never grow leaves", "They require synthetic dye", "a", "Native species are adapted to local soil and climate."),
        ("Why must wetlands be protected?", "They harbor rich biodiversity, buffer floods, and filter water", "They produce plastic waste", "They cause droughts", "They block groundwater recharge", "a", "Wetlands act as nature's kidneys and flood sponges."),
        ("How does high biodiversity make an ecosystem stronger?", "It provides resilience against pests, disease, and climate shifts", "It eliminates all predators", "It stops nutrient cycling", "It prevents photosynthesis", "a", "Diverse ecosystems recover faster from disturbances."),
    ],
    "sustainable-lifestyle": [
        ("What does a zero-waste lifestyle aim to do?", "Prevent trash by refusing single-use items and reusing materials", "Burn garbage in backyards", "Buy disposable cutlery daily", "Hide trash in drawers", "a", "Zero-waste prioritizes refusal and reuse over disposal."),
        ("Which bag is the best reusable alternative to single-use plastic bags?", "Washable cloth or jute bag", "Thin disposable polythene", "Foam wrapping", "Single-use paper cup", "a", "One sturdy cloth bag replaces hundreds of plastic bags."),
        ("Why does buying local seasonal produce lower environmental impact?", "It cuts long-distance refrigeration and transport emissions", "It requires air freight", "It uses extra plastic crates", "It depletes local soil", "a", "Shorter supply chains save fuel and keep food fresher."),
        ("What is a major environmental cost of fast fashion?", "High water use, textile waste, and synthetic microfibers", "Zero fabric production", "Longer garment lifespan", "Natural forest expansion", "a", "Wearing clothes longer and repairing cuts textile pollution."),
        ("Which kitchen practice reduces food waste at home?", "Meal planning and storing leftovers properly", "Over-buying perishables daily", "Discarding ugly fruit immediately", "Skipping fridge checks", "a", "Planning portions keeps edible food out of landfills."),
        ("How does carpooling make daily commutes greener?", "Sharing rides cuts per-person fuel use and traffic congestion", "It doubles the cars on road", "It wastes extra seats", "It lowers tire grip", "a", "Fewer cars on the road mean lower fuel burn and emissions."),
    ],
    "pollution-control": [
        ("What is a major cause of river pollution in cities?", "Untreated domestic sewage and industrial effluents", "Clean rainwater", "Native river fish", "Sunlight reflection", "a", "Treating wastewater before discharge keeps rivers alive."),
        ("What is a documented health effect of chronic noise pollution?", "Hearing loss, sleep disruption, and elevated stress", "Stronger eyesight", "Faster plant growth", "Lower blood pressure", "a", "Controlling horns and noisy machinery protects health."),
        ("Why must biomedical waste be segregated from regular trash?", "It carries pathogens and sharps that endanger sanitation workers", "It turns into garden compost", "It is made of pure paper", "It smells pleasant", "a", "Color-coded biomedical disposal prevents infection spread."),
        ("What causes soil contamination near unmanaged dumps?", "Leachate from batteries, plastics, and chemical waste", "Earthworm burrows", "Fallen autumn leaves", "Rainwater infiltration alone", "a", "Safe landfills and recycling keep toxins out of soil."),
        ("What are microplastics?", "Tiny plastic fragments under 5 mm that enter water and food chains", "Large steel beams", "Biodegradable bamboo fibers", "Clay minerals", "a", "Reducing single-use plastic stops microplastic shedding."),
        ("Where should used household batteries be disposed of?", "At designated battery/e-waste drop-off points", "In kitchen compost", "In regular drains", "In open bonfires", "a", "Battery recycling prevents heavy metal soil poisoning."),
    ],
    "green-mobility": [
        ("Which transport option produces zero tailpipe emissions while moving?", "Walking, cycling, or battery electric transit", "Diesel truck", "Two-stroke scooter", "Coal locomotive", "a", "Human-powered and electric modes cut street-level pollution."),
        ("What does last-mile connectivity mean in urban transit?", "Convenient links between metro/bus stations and home or work", "Driving on highways only", "Shipping cargo overseas", "Parking in bike lanes", "a", "E-rickshaws, cycles, and safe footpaths make transit practical."),
        ("Why is public bus or metro travel greener per passenger than solo cars?", "It moves dozens of people using a fraction of the space and fuel", "Buses carry one rider each", "Cars use zero fuel", "Trains fly overhead", "a", "High-occupancy transit dramatically cuts per-capita CO2."),
        ("What city street feature encourages more people to cycle safely?", "Dedicated protected cycling lanes and shaded crossings", "Removing all sidewalks", "Raising speed limits", "Blocking intersections", "a", "Safe infrastructure makes cycling accessible to all ages."),
        ("What is trip chaining?", "Combining multiple errands into a single planned route", "Driving back and forth for each item", "Leaving the engine running", "Using three cars together", "a", "Trip chaining eliminates redundant cold-start trips."),
        ("What is an electric vehicle's main tailpipe advantage in cities?", "Zero direct tailpipe pollutants like NOx and soot", "Loud engine roar", "Higher oil leaks", "Needs leaded petrol", "a", "EVs improve urban street air quality, especially with clean power."),
    ],
    "circular-economy": [
        ("What does a circular economy try to eliminate?", "Waste and single-use linear 'take-make-dispose' loops", "Product repair", "Material recovery", "Modular design", "a", "Circular systems keep materials in productive use longer."),
        ("What is upcycling?", "Transforming discarded items into higher-value useful products", "Dumping items in rivers", "Shredding usable clothes", "Burning cardboard", "a", "Upcycling extends material life creatively."),
        ("Why is a 'right to repair' culture important for electronics?", "Fixing devices extends lifespan and cuts e-waste", "It forces yearly replacements", "It increases mining demand", "It bans spare parts", "a", "Repairing phones and appliances saves raw materials."),
        ("What does life-cycle thinking evaluate for a product?", "Impacts from raw material extraction through use and end-of-life", "Only the store price tag", "Only box color", "Only shipping label font", "a", "Life-cycle assessment prevents shifting pollution downstream."),
        ("Which business model supports a circular economy?", "Product-as-a-service, refurbishment, and take-back programs", "Planned obsolescence", "Non-recyclable multi-layer packaging", "Single-use giveaways", "a", "Refurbishing and sharing maximize utilization per item."),
        ("Why does recycling aluminum cans save huge amounts of energy?", "Remelting recycled aluminum uses ~95% less energy than refining ore", "Aluminum melts only in space", "Ore requires zero electricity", "Recycling adds weight", "a", "Recycled metals conserve both energy and bauxite reserves."),
    ],
}

LEVEL_THEMES = [
    ("Fundamentals", "core concepts", 10, 40, 10),
    ("Daily Habits", "everyday home actions", 10, 45, 12),
    ("Campus & Community", "school and neighborhood practices", 12, 50, 14),
    ("Urban Systems", "city infrastructure and services", 12, 55, 15),
    ("Resource Efficiency", "cutting waste and conserving resources", 14, 60, 16),
    ("Diagnostics & Causes", "identifying root causes of environmental harm", 15, 65, 18),
    ("Solutions & Technology", "clean technologies and practical fixes", 16, 70, 20),
    ("Policy & Standards", "guidelines, ratings, and civic rules", 18, 75, 22),
    ("Systems Thinking", "interconnected ecological and climate impacts", 20, 80, 25),
    ("Mastery Challenge", "applied sustainability decision-making", 25, 100, 30),
]

BADGES = [
    ("B01", "First Steps", "Pass your first quiz level.", "🌱", "levels_passed", 1),
    ("B02", "Week Streak", "Reach a 7-day eco streak.", "🔥", "streak_days", 7),
    ("B03", "Month Streak", "Reach a 30-day eco streak.", "🏆", "streak_days", 30),
    ("B04", "Quiz Master", "Pass 10 levels with 80% or higher.", "🧠", "levels_passed_80", 10),
    ("B05", "Daily Devotee", "Complete 15 daily quizzes.", "📅", "daily_quizzes", 15),
    ("B06", "Eco Warrior", "Get 10 eco challenges approved.", "🛡️", "challenges_approved", 10),
    ("B07", "Challenge Champion", "Get 25 eco challenges approved.", "👑", "challenges_approved", 25),
    ("B08", "Water Saver", "Complete 5 water conservation challenges.", "💧", "water_challenges", 5),
    ("B09", "Waste Wizard", "Complete 5 waste management challenges.", "♻️", "waste_challenges", 5),
    ("B10", "Energy Expert", "Complete 5 energy saving challenges.", "⚡", "energy_challenges", 5),
    ("B11", "Perfect Score", "Score 100% on any quiz level.", "💯", "perfect_score", 1),
    ("B12", "Comeback Kid", "Pass a level after 2 failed attempts.", "💪", "comeback_pass", 1),
    ("B13", "Night Owl", "Complete a quiz after 9 PM.", "🦉", "night_quiz", 1),
    ("B14", "Early Bird", "Complete a quiz before 7 AM.", "🐦", "early_quiz", 1),
    ("B15", "Collector", "Earn 500 Eco Coins.", "🪙", "eco_coins", 500),
    ("B16", "Coin Bank", "Hold 1,000 Eco Coins.", "🏦", "eco_coins", 1000),
    ("B17", "Rising Star", "Reach 500 total XP.", "⭐", "xp_total", 500),
    ("B18", "Eco Scholar", "Pass 25 quiz levels.", "🎓", "levels_passed", 25),
    ("B19", "Halfway Hero", "Pass 50 quiz levels.", "🌿", "levels_passed", 50),
    ("B20", "Green Legend", "Pass all 100 quiz levels.", "🌍", "levels_passed", 100),
    ("B21", "Action Starter", "Get your first eco challenge approved.", "✅", "challenges_approved", 1),
    ("B22", "Challenge Legend", "Get 50 eco challenges approved.", "🏅", "challenges_approved", 50),
    ("B23", "Climate Guardian", "Complete 3 climate change challenges.", "🌡️", "climate_challenges", 3),
    ("B24", "Clean Air Ally", "Complete 3 air quality challenges.", "🌬️", "air_challenges", 3),
    ("B25", "Biodiversity Keeper", "Complete 3 biodiversity challenges.", "🦋", "biodiversity_challenges", 3),
    ("B26", "Mindful Living", "Complete 3 sustainable lifestyle challenges.", "🛍️", "lifestyle_challenges", 3),
    ("B27", "Pollution Fighter", "Complete 3 pollution control challenges.", "🧹", "pollution_challenges", 3),
    ("B28", "Green Commuter", "Complete 3 green mobility challenges.", "🚲", "mobility_challenges", 3),
    ("B29", "Circular Pioneer", "Complete 3 circular economy challenges.", "🔄", "circular_challenges", 3),
    ("B30", "Mission Explorer", "Complete 5 eco action missions.", "🧭", "missions_completed", 5),
    ("B31", "Quiz Enthusiast", "Complete 25 quiz attempts.", "📚", "total_quizzes", 25),
    ("B32", "XP Titan", "Reach 2,500 total XP.", "💎", "xp_total", 2500),
]

CHALLENGES = [
    ("C01", "Cloth Bag Week", "Carry a reusable cloth bag for one week of shopping.", "sustainable-lifestyle", 50, 20),
    ("C02", "Leak Audit", "Audit home water taps and fix or report one leak.", "water-conservation", 60, 25),
    ("C03", "Kitchen Waste Segregation", "Segregate wet and dry kitchen waste for 7 days.", "waste-management", 60, 25),
    ("C04", "Plant a Native Sapling", "Plant and care for one native sapling in your neighborhood or campus.", "biodiversity", 80, 30),
    ("C05", "Walk or Cycle Short Trips", "Walk or cycle for 3 short trips under 2 km.", "green-mobility", 50, 20),
    ("C06", "Switch to LEDs", "Replace old incandescent/CFL bulbs with energy-saving LEDs.", "energy-saving", 60, 25),
    ("C07", "Safe E-Waste Drop", "Collect old batteries or cables and drop them at an e-waste bin.", "pollution-control", 70, 25),
    ("C08", "Home Composting", "Compost kitchen scraps for 2 weeks.", "waste-management", 80, 35),
    ("C09", "Zero Single-Use Plastic", "Refuse disposable plastic cutlery, straws, and cups for one week.", "pollution-control", 65, 25),
    ("C10", "Campus Clean-Up", "Organize or join a campus or park clean-up drive.", "waste-management", 90, 40),
    ("C11", "Cut Food Waste", "Measure and reduce household food waste for 7 days.", "climate-change", 60, 20),
    ("C12", "Public Transit Week", "Take public bus or metro twice instead of a private car.", "green-mobility", 55, 20),
    ("C13", "Rainwater Capture Demo", "Set up or document a rainwater harvesting demo container.", "water-conservation", 75, 30),
    ("C14", "Digital Declutter", "Delete unused cloud files and emails to save server energy.", "energy-saving", 40, 15),
    ("C15", "Repair Instead of Replace", "Repair one broken household item instead of throwing it away.", "circular-economy", 70, 30),
    ("C16", "Donate Usable Items", "Donate 5 usable books or clothes for reuse.", "circular-economy", 60, 25),
    ("C17", "No-Idle Traffic Pledge", "Switch off vehicle engines at signals longer than 30 seconds.", "air-quality", 50, 20),
    ("C18", "Paperless Study Week", "Go paperless for one week of class notes using reusable/digital tools.", "sustainable-lifestyle", 50, 20),
    ("C19", "Neighborhood Bird Water", "Place and refill clean bird-water bowls in summer/dry weeks.", "biodiversity", 45, 15),
    ("C20", "Standby Power Audit", "Identify and switch off phantom standby loads at home.", "energy-saving", 55, 20),
    ("C21", "Glass & Metal Recycling", "Separate and recycle clean glass jars and aluminum cans for 7 days.", "waste-management", 55, 20),
    ("C22", "Zero-Waste Lunchbox", "Pack waste-free lunches in reusable containers for 5 days.", "waste-management", 55, 20),
    ("C23", "Leaf Mulch Pit", "Collect fallen dry leaves for mulching or community composting instead of burning.", "waste-management", 65, 25),
    ("C24", "Bucket Wash Switch", "Wash a bicycle or vehicle using a single bucket instead of a running hose.", "water-conservation", 50, 20),
    ("C25", "Faucet Aerator Check", "Check or install low-flow aerators on kitchen or washbasin taps.", "water-conservation", 65, 25),
    ("C26", "RO Reject Water Reuse", "Capture and reuse RO purifier reject water for mopping or garden plants.", "water-conservation", 60, 25),
    ("C27", "Short Shower Timer", "Keep showers under 5 minutes for 5 consecutive days.", "water-conservation", 50, 20),
    ("C28", "24C AC Comfort Pledge", "Set room cooling to 24C or higher and use ceiling fans to save energy.", "energy-saving", 55, 20),
    ("C29", "Daylight Study Setup", "Use natural daylight instead of artificial bulbs during daytime study.", "energy-saving", 45, 15),
    ("C30", "Solar Power Field Note", "Document a rooftop solar installation or solar street light in your area.", "energy-saving", 60, 25),
    ("C31", "Plant-Rich Meal Day", "Choose seasonal plant-based meals for 3 days to cut food carbon footprint.", "climate-change", 55, 20),
    ("C32", "Carbon Footprint Log", "Calculate your weekly commute and electricity carbon footprint and set a cut target.", "climate-change", 70, 25),
    ("C33", "Cool Roof Shading", "Use curtains, blinds, or shade plants to reduce daytime indoor heat gain.", "climate-change", 50, 20),
    ("C34", "Local Seasonal Produce", "Buy locally grown seasonal fruits or vegetables for one week.", "climate-change", 55, 20),
    ("C35", "No-Burn Yard Pledge", "Keep dry leaves and garden trimmings out of open fires for 14 days.", "air-quality", 60, 25),
    ("C36", "Indoor Air Plants", "Maintain indoor air-purifying plants and ensure cross-ventilation daily.", "air-quality", 50, 20),
    ("C37", "AQI Daily Tracker", "Log local AQI readings for 5 days and share clean-air tips with peers.", "air-quality", 55, 20),
    ("C38", "Green Dust Barrier", "Help water or plant groundcover on bare dusty soil patches near home or campus.", "air-quality", 65, 25),
    ("C39", "Pollinator Corner", "Grow flowering native herbs or marigolds in pots to support bees and butterflies.", "biodiversity", 65, 25),
    ("C40", "Campus Biodiversity Map", "Photograph and identify 5 native bird, insect, or plant species locally.", "biodiversity", 70, 30),
    ("C41", "Seed Ball Drive", "Prepare and disperse 10 native seed balls before local rains.", "biodiversity", 75, 30),
    ("C42", "Refillable Bottle Habit", "Carry a reusable steel or glass water bottle everywhere for 7 days.", "sustainable-lifestyle", 45, 15),
    ("C43", "Slow Fashion Swap", "Swap, mend, or re-wear an existing outfit instead of buying fast fashion.", "sustainable-lifestyle", 60, 25),
    ("C44", "Eco-Friendly Cleaners", "Replace one harsh chemical cleaner with biodegradable citrus/vinegar cleaner.", "sustainable-lifestyle", 55, 20),
    ("C45", "Oil-Free Drain Pledge", "Collect used cooking oil safely instead of pouring it into kitchen drains.", "pollution-control", 60, 25),
    ("C46", "Silent Zone Awareness", "Avoid unnecessary honking and observe quiet-zone norms for a week.", "pollution-control", 45, 15),
    ("C47", "Battery Drop Box", "Set up a small household jar to collect dead batteries for safe recycling.", "pollution-control", 55, 20),
    ("C48", "Carpool Campus Ride", "Share a carpool or shared auto ride with peers for 3 commutes.", "green-mobility", 60, 25),
    ("C49", "Trip Chaining Plan", "Combine 3 separate errands into a single planned trip to cut fuel use.", "green-mobility", 50, 20),
    ("C50", "Tire Pressure Check", "Check vehicle or cycle tire pressure for safer, fuel-efficient rides.", "green-mobility", 45, 15),
    ("C51", "Glass Jar Upcycle", "Upcycle empty glass jars or containers into planters or desk organizers.", "circular-economy", 55, 20),
    ("C52", "Textbook Exchange", "Pass on or borrow used textbooks/notes instead of buying brand-new copies.", "circular-economy", 65, 25),
]

FACTS_AND_TIPS = [
    ("fact", "waste-management", "Composting Impact", "Composting organic kitchen scraps can divert up to 30% of household waste away from methane-emitting landfills."),
    ("fact", "climate-change", "Cycling Carbon Savings", "Replacing a single 5 km car commute with cycling saves roughly 1 kg of CO2 emissions per trip."),
    ("fact", "water-conservation", "Dripping Tap Loss", "Fixing a dripping tap that leaks once per second can save over 10,000 liters of freshwater a year."),
    ("fact", "energy-saving", "LED Efficiency", "LED bulbs use up to 80% less electricity and last up to 25 times longer than traditional incandescent bulbs."),
    ("tip", "energy-saving", "Unplug Chargers", "Switch off power strips overnight to eliminate phantom standby power draw from chargers and monitors."),
    ("tip", "water-conservation", "Bucket Car Wash", "Use a bucket instead of an open hose when washing vehicles or balconies to save hundreds of liters of water."),
    ("tip", "sustainable-lifestyle", "Carry Reusable Bag", "Keep a foldable cloth bag in your backpack so you never need single-use plastic bags at checkout."),
    ("tip", "waste-management", "Segregate Wet & Dry", "Maintain separate wet and dry waste bins at home so recyclables stay clean and compostables stay pure."),
]

SCENARIO_CONTEXTS = [
    ("At home", "in a daily household routine"),
    ("On campus", "during a school or college eco-drive"),
    ("In your neighborhood", "for a community awareness program"),
    ("During a weekend audit", "when checking sustainability habits"),
    ("In a city ward", "as part of a local green-action plan"),
    ("In a hostel or apartment", "with shared student facilities"),
    ("During an eco-club workshop", "while guiding peers"),
    ("In a local market", "when making everyday consumer choices"),
    ("For a municipal survey", "comparing practical green options"),
    ("In an annual green challenge", "aiming for measurable impact"),
    ("In a practical lab check", "evaluating real-world outcomes"),
]


def _build_question_variants(cat_slug, cat_name, base_items, level_idx, level_obj):
    """Generate 11 distinct questions for a given level (100 levels x 11 = 1,100 questions)."""
    variants = []
    theme_name, _, weight, _, _ = LEVEL_THEMES[level_idx]
    for q_idx in range(11):
        base = base_items[q_idx % len(base_items)]
        q_text, a, b, c, d, correct, explanation = base
        ctx_prefix, ctx_detail = SCENARIO_CONTEXTS[(level_idx + q_idx) % len(SCENARIO_CONTEXTS)]
        prompt = f"[L{level_obj.level_number} · {theme_name}] {ctx_prefix} ({ctx_detail}): {q_text}"
        variants.append((cat_slug, cat_name, prompt, a, b, c, d, correct, weight, explanation))
    return variants


def seed_all():
    """Idempotently seed 10 categories, 100 levels, 1,100 questions, 32 badges, and 52 challenges."""
    cat_by_slug = {c.slug: c for c in Category.query.all()}
    for slug, name, desc, icon in CATEGORIES:
        if slug not in cat_by_slug:
            cat = Category(slug=slug, name=name, description=desc, icon=icon)
            db.session.add(cat)
            cat_by_slug[slug] = cat
    db.session.flush()

    level_by_number = {lv.level_number: lv for lv in Level.query.all()}
    for cat_idx, (slug, name, _, _) in enumerate(CATEGORIES):
        cat = cat_by_slug[slug]
        for level_idx, (theme_name, _, weight, xp_reward, coin_reward) in enumerate(LEVEL_THEMES):
            level_num = cat_idx * 10 + level_idx + 1
            if level_num not in level_by_number:
                lv = Level(
                    category_id=cat.id,
                    level_number=level_num,
                    title=f"{name}: {theme_name}",
                    difficulty_weight=weight,
                    pass_percentage=60,
                    xp_reward=xp_reward,
                    coin_reward=coin_reward,
                )
                db.session.add(lv)
                level_by_number[level_num] = lv
    db.session.flush()

    existing_prompts = {row[0] for row in db.session.query(QuizQuestion.question).all()}
    added_questions = 0
    for cat_idx, (slug, name, _, _) in enumerate(CATEGORIES):
        cat = cat_by_slug[slug]
        base_items = BASE_BANK[slug]
        for level_idx in range(10):
            level_num = cat_idx * 10 + level_idx + 1
            lv = level_by_number[level_num]
            for (_, _, prompt, a, b, c, d, correct, weight, explanation) in _build_question_variants(
                slug, name, base_items, level_idx, lv
            ):
                if prompt in existing_prompts:
                    continue
                q = QuizQuestion(
                    category=slug,
                    category_id=cat.id,
                    level_id=lv.id,
                    question=prompt,
                    option_a=a,
                    option_b=b,
                    option_c=c,
                    option_d=d,
                    correct_option=correct,
                    difficulty_weight=weight,
                    explanation=explanation,
                )
                db.session.add(q)
                db.session.flush()
                for key, text in (("a", a), ("b", b), ("c", c), ("d", d)):
                    db.session.add(AnswerOption(
                        question_id=q.id,
                        option_key=key,
                        option_text=text,
                        is_correct=(key == correct),
                    ))
                existing_prompts.add(prompt)
                added_questions += 1

    existing_badges = {b.code for b in Badge.query.all()}
    for code, name, desc, icon, ctype, threshold in BADGES:
        if code not in existing_badges:
            db.session.add(Badge(
                code=code, name=name, description=desc,
                icon=icon, criteria_type=ctype, threshold=threshold,
            ))

    existing_challenges = {ch.code for ch in Challenge.query.all()}
    for code, title, desc, cat_slug, xp_rew, coin_rew in CHALLENGES:
        if code not in existing_challenges:
            db.session.add(Challenge(
                code=code, title=title, description=desc,
                category_slug=cat_slug, xp_reward=xp_rew, coin_reward=coin_rew, active=True,
            ))

    existing_facts_tips = {(item.kind, item.category, item.title) for item in EcoFactTip.query.all()}
    for kind, cat_slug, title, content in FACTS_AND_TIPS:
        if (kind, cat_slug, title) not in existing_facts_tips:
            db.session.add(EcoFactTip(
                kind=kind, category=cat_slug, title=title, content=content, active=True,
            ))

    db.session.commit()
    return {
        "categories": Category.query.count(),
        "levels": Level.query.count(),
        "questions_added": added_questions,
        "questions_total": QuizQuestion.query.count(),
        "badges": Badge.query.count(),
        "challenges": Challenge.query.count(),
        "facts_tips": EcoFactTip.query.count(),
    }


if __name__ == "__main__":
    from app import app

    with app.app_context():
        db.create_all()
        summary = seed_all()
        print(
            f"Seeded: {summary['categories']} categories, {summary['levels']} levels, "
            f"{summary['questions_total']} questions (+{summary['questions_added']} new), "
            f"{summary['badges']} badges, {summary['challenges']} challenges."
        )
