"""Verified curated Indian road-rule curriculum and starter MCQ bank."""

CURATED_TOPICS: list[dict] = [
    {
        "slug": "indian-traffic-signs-markings",
        "title": "Indian Traffic Signs & Road Markings",
        "category": "road_rules",
        "description": "Mandatory, cautionary, and informatory signs under IRC:67 along with solid/broken road markings.",
        "curated_summary": (
            "Indian road signs are grouped into Mandatory/Regulatory (circular, red border or blue disc), "
            "Cautionary/Warning (equilateral triangle with red border), and Informatory (rectangular). "
            "Solid yellow/white center lines prohibit overtaking, while broken white lines permit safe lane changes."
        ),
        "key_rules": [
            "Circular signs with red borders are mandatory (e.g., No Entry, Speed Limit); octagonal red sign means STOP.",
            "Triangular signs with red borders warn of upcoming hazards such as steep hills, intersections, or schools.",
            "Blue circular signs indicate compulsory actions such as Keep Left or Compulsory Ahead.",
            "Never cross a continuous solid yellow center line to overtake.",
        ],
        "source_reference": "IRC:67-2022 & Motor Vehicles (Driving) Regulations, 2017",
        "order_index": 1,
    },
    {
        "slug": "traffic-signals",
        "title": "Traffic Signals",
        "category": "road_rules",
        "description": "Red, amber (yellow), green, flashing signals, stop lines, and pedestrian zebra crossings.",
        "curated_summary": (
            "At signalized intersections in India, RED means stop completely behind the white stop line before the "
            "zebra crossing. AMBER warns that the signal is changing to red—stop safely unless too close to stop. "
            "GREEN permits proceeding only when the intersection is clear of pedestrians and cross-traffic."
        ),
        "key_rules": [
            "Always stop behind the white stop line, never on the pedestrian zebra crossing.",
            "Flashing red signal requires a complete stop before proceeding with caution.",
            "Flashing amber means slow down and proceed cautiously, yielding to pedestrians.",
            "A green filter arrow allows movement only in the indicated direction after yielding to pedestrians.",
        ],
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 9",
        "order_index": 2,
    },
    {
        "slug": "right-of-way-junctions",
        "title": "Right-of-Way & Junctions",
        "category": "road_rules",
        "description": "Priority rules at uncontrolled intersections, roundabouts, and emergency vehicles.",
        "curated_summary": (
            "At uncontrolled junctions in India, traffic already on the main road or approaching from the right "
            "generally has priority. At roundabouts, yield to traffic circulating from your right (clockwise). "
            "Emergency vehicles with sirens/beacons always have absolute right-of-way."
        ),
        "key_rules": [
            "Yield to traffic approaching from your right at uncontrolled junctions and roundabouts.",
            "Slow down and check both directions before entering any intersection, even on green.",
            "Always give clear way to ambulances, fire engines, and police vehicles with active sirens.",
            "Never block an intersection box when exit traffic is backed up.",
        ],
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 8 & 10",
        "order_index": 3,
    },
    {
        "slug": "left-hand-traffic-lane-discipline",
        "title": "Left-Hand Traffic & Lane Discipline",
        "category": "road_rules",
        "description": "Keeping left in India, lane centering, slow-vehicle lanes, and mirror usage.",
        "curated_summary": (
            "India follows Left-Hand Traffic (LHT) with Right-Hand-Drive (RHD) vehicles. Drivers must keep as close "
            "to the left side of the road as safe, reserving right lanes on multi-lane roads for faster traffic and "
            "overtaking."
        ),
        "key_rules": [
            "Keep to the left lane on two-way roads and stay centered between lane markings.",
            "Use the right lane on multi-lane highways only for overtaking, then return left safely.",
            "Check center and side mirrors every 6–8 seconds and before any steering input.",
            "Leave extra lateral clearance when passing two-wheelers and auto-rickshaws.",
        ],
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 4 & 5",
        "order_index": 4,
    },
    {
        "slug": "overtaking-safe-lane-changes",
        "title": "Overtaking & Safe Lane Changes",
        "category": "road_rules",
        "description": "MSM routine (Mirror-Signal-Maneuver), overtaking from the right, and no-overtake zones.",
        "curated_summary": (
            "In India, overtaking is permitted only from the right side (except when the front vehicle is turning right). "
            "Follow Mirror → Signal → Blind-spot check → Maneuver, and never overtake at blind curves, crests, "
            "pedestrian crossings, junctions, or across solid lines."
        ),
        "key_rules": [
            "Overtake from the right side only when forward visibility is clear and safe.",
            "Never overtake across solid yellow lines, on bridges, curves, hills, or zebra crossings.",
            "Activate the right indicator early, check mirrors and blind spot, then move smoothly.",
            "Return to the left lane only after seeing the overtaken vehicle clearly in your interior mirror.",
        ],
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 12",
        "order_index": 5,
    },
    {
        "slug": "vehicle-controls-manual-transmission",
        "title": "Vehicle Controls & Manual Transmission",
        "category": "vehicle_handling",
        "description": "ABC pedals (Accelerator, Brake, Clutch), gear ratios, biting point, and preventing stalls.",
        "curated_summary": (
            "Manual cars in India use RHD layout with ABC pedals from right to left: Accelerator (right), "
            "Brake (center), and Clutch (left). Smooth starts require finding the clutch biting point and matching "
            "engine RPM to the selected gear."
        ),
        "key_rules": [
            "Operate the clutch smoothly with the left foot; use the right foot for both brake and accelerator.",
            "Start from standstill in 1st gear and shift up progressively as speed rises.",
            "Depress the clutch fully before changing gears or coming to a complete stop to prevent stalling.",
            "Do not rest your foot on the clutch pedal while cruising (riding the clutch).",
        ],
        "source_reference": "DriveX Curated Driving Curriculum — Module 2",
        "order_index": 6,
    },
    {
        "slug": "hill-starts",
        "title": "Hill Starts",
        "category": "vehicle_handling",
        "description": "Preventing rollback on inclines using brake/handbrake, clutch biting point, and throttle.",
        "curated_summary": (
            "On an uphill slope, hold the vehicle with the footbrake or handbrake, select 1st gear, bring the clutch "
            "smoothly to the biting point while applying gentle throttle, and release the brake smoothly as the car "
            "pulls forward without rolling backwards."
        ),
        "key_rules": [
            "Keep the brake/handbrake engaged until the clutch reaches the biting point.",
            "Listen and feel for the slight dip/engine load indicating clutch engagement.",
            "Avoid excessive revving, which wears the clutch and causes wheelspin.",
            "Maintain safe following distance behind vehicles on inclines in case they roll back.",
        ],
        "source_reference": "DriveX Curated Driving Curriculum — Module 3",
        "order_index": 7,
    },
    {
        "slug": "parallel-reverse-parking",
        "title": "Parallel & Reverse Parking",
        "category": "vehicle_handling",
        "description": "Reference points, slow speed control, counter-steering, and mirror checks in parking bays.",
        "curated_summary": (
            "Safe parking relies on low crawling speed, 360-degree observation, and accurate steering timing. "
            "In India (LHT), curbside parallel parking is typically performed on the left side of the street."
        ),
        "key_rules": [
            "Check all mirrors and blind spots before engaging reverse gear.",
            "Keep speed slow using clutch/brake control; steer smoothly without rushing.",
            "In parallel parking, align parallel to the front car before reversing and counter-steering.",
            "Stop completely before shifting between reverse and forward gears.",
        ],
        "source_reference": "DriveX Curated Driving Curriculum — Modules 4 & 5",
        "order_index": 8,
    },
    {
        "slug": "defensive-driving",
        "title": "Defensive Driving",
        "category": "safety",
        "description": "Two-second following rule, hazard anticipation, blind spots, and monsoon/night safety.",
        "curated_summary": (
            "Defensive driving anticipates hazards before they become emergencies. Maintain at least a 2-second gap "
            "(4 seconds in rain), scan far ahead, watch for unpredictable pedestrians/two-wheelers, and adjust speed "
            "to road and visibility conditions."
        ),
        "key_rules": [
            "Maintain at least a 2-second following distance in dry weather and 4+ seconds in rain.",
            "Dip headlights to low beam when approaching oncoming traffic or following another vehicle at night.",
            "Cover the brake near schools, bus stops, markets, and blind intersections.",
            "Never drive under the influence of alcohol or use a handheld mobile phone.",
        ],
        "source_reference": "Motor Vehicles Act, 1988 (Sec. 184/185) & MoRTH Road Safety Guidelines",
        "order_index": 9,
    },
    {
        "slug": "basic-vehicle-maintenance",
        "title": "Basic Vehicle Maintenance",
        "category": "maintenance",
        "description": "Tyre pressure/tread, engine oil, coolant, brake fluid, lights, and mandatory documents.",
        "curated_summary": (
            "Regular pre-drive checks keep training and personal vehicles safe: inspect tyre tread and pressure, "
            "check brake/indicator lights, top up windshield washer and coolant, watch dashboard warning lights, and "
            "carry valid RC, Insurance, PUC, and Driving Licence."
        ),
        "key_rules": [
            "Check tyre pressure when tyres are cold and ensure tread depth is above 1.6 mm.",
            "Never open a hot radiator/coolant cap; check coolant level only when the engine is cool.",
            "Test headlights, brake lights, horn, and indicators before every trip.",
            "Carry valid Registration (RC), Insurance, PUC certificate, and Driving/Learner Licence.",
        ],
        "source_reference": "Central Motor Vehicles Rules (CMVR) & DriveX Maintenance Guide",
        "order_index": 10,
    },
]

CURATED_MCQS: list[dict] = [
    # Topic 1: Indian Traffic Signs & Road Markings
    {
        "topic_slug": "indian-traffic-signs-markings",
        "difficulty": "beginner",
        "question_text": "What shape is a mandatory STOP sign in India?",
        "options": ["Octagonal (8-sided) red sign", "Blue circular sign", "Yellow triangular sign", "Green rectangular sign"],
        "correct_option_index": 0,
        "explanation": "Under IRC:67, the STOP sign is uniquely octagonal with a red background and white border/text so drivers recognize it from any angle.",
        "source_reference": "IRC:67-2022",
    },
    {
        "topic_slug": "indian-traffic-signs-markings",
        "difficulty": "beginner",
        "question_text": "What does a triangular sign with a red border indicate?",
        "options": ["Cautionary / warning of an upcoming hazard", "Mandatory speed limit", "Parking permitted", "One-way street"],
        "correct_option_index": 0,
        "explanation": "Equilateral triangles with red borders are cautionary signs warning drivers of hazards ahead (e.g., steep hill, school zone, sharp curve).",
        "source_reference": "IRC:67-2022",
    },
    {
        "topic_slug": "indian-traffic-signs-markings",
        "difficulty": "intermediate",
        "question_text": "What does a continuous solid yellow line in the center of the road mean?",
        "options": ["Do not cross the line to overtake", "Overtake freely from either side", "Reserved for two-wheelers", "Pedestrian footpath"],
        "correct_option_index": 0,
        "explanation": "A continuous solid yellow center line prohibits crossing into the opposing lane to overtake due to limited visibility or hazard.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017",
    },
    # Topic 2: Traffic Signals
    {
        "topic_slug": "traffic-signals",
        "difficulty": "beginner",
        "question_text": "When a traffic signal turns RED, where should you stop your vehicle?",
        "options": ["Completely behind the white stop line before the zebra crossing", "Directly on top of the zebra crossing", "In the middle of the junction", "Only if a traffic police officer is present"],
        "correct_option_index": 0,
        "explanation": "Vehicles must stop behind the white stop line so the pedestrian zebra crossing remains clear and safe.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 9",
    },
    {
        "topic_slug": "traffic-signals",
        "difficulty": "beginner",
        "question_text": "What does a flashing RED traffic light indicate?",
        "options": ["Come to a complete stop and proceed only when safe", "Accelerate quickly through the junction", "Signal is broken; ignore it", "Turn left without checking"],
        "correct_option_index": 0,
        "explanation": "A flashing red light acts like a STOP sign: come to a full stop behind the line, check cross-traffic and pedestrians, then proceed.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 9",
    },
    {
        "topic_slug": "traffic-signals",
        "difficulty": "intermediate",
        "question_text": "What does a steady AMBER (yellow) signal mean as you approach a junction?",
        "options": ["Prepare to stop safely behind the stop line unless already too close to stop safely", "Speed up to beat the red light", "Sound the horn continuously", "Reverse immediately"],
        "correct_option_index": 0,
        "explanation": "Amber warns that the signal is about to turn red; drivers must stop safely before the stop line if they can do so without harsh braking.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 9",
    },
    # Topic 3: Right-of-Way & Junctions
    {
        "topic_slug": "right-of-way-junctions",
        "difficulty": "beginner",
        "question_text": "Which vehicles must always be given immediate right-of-way?",
        "options": ["Ambulances, fire engines, and police vehicles with active sirens/beacons", "Heavy commercial trucks", "Vehicles honking repeatedly", "Taxis and buses only"],
        "correct_option_index": 0,
        "explanation": "Emergency vehicles responding with sirens or beacons always have priority; drivers must safely pull aside to clear a path.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 10",
    },
    {
        "topic_slug": "right-of-way-junctions",
        "difficulty": "intermediate",
        "question_text": "When entering a roundabout in India, which traffic has priority?",
        "options": ["Traffic already circulating in the roundabout from your right", "Traffic entering from your left", "Vehicles behind you", "Only two-wheelers"],
        "correct_option_index": 0,
        "explanation": "In India's left-hand traffic system, roundabout traffic moves clockwise, so entering drivers must yield to vehicles already circulating from the right.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 8",
    },
    {
        "topic_slug": "right-of-way-junctions",
        "difficulty": "advanced",
        "question_text": "If your traffic light is green, but the exit of the junction is blocked by queued vehicles, what should you do?",
        "options": ["Wait behind the stop line until space clears on the far side", "Enter the junction and stop in the middle", "Use the oncoming lane to bypass", "Honk until cars move"],
        "correct_option_index": 0,
        "explanation": "Entering a blocked junction causes gridlock and blocks cross-traffic when the signal changes.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017",
    },
    # Topic 4: Left-Hand Traffic & Lane Discipline
    {
        "topic_slug": "left-hand-traffic-lane-discipline",
        "difficulty": "beginner",
        "question_text": "Which side of the road must vehicles normally keep to in India?",
        "options": ["The left side of the road", "The right side of the road", "The center of the road", "Either side depending on speed"],
        "correct_option_index": 0,
        "explanation": "India follows Left-Hand Traffic (LHT); vehicles must keep to the left and use the right lane only for overtaking or right turns.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 4",
    },
    {
        "topic_slug": "left-hand-traffic-lane-discipline",
        "difficulty": "intermediate",
        "question_text": "On a multi-lane highway in India, what is the primary purpose of the rightmost lane?",
        "options": ["Overtaking faster-moving traffic before returning left", "Parking and loading", "Slow-moving heavy vehicles", "Two-wheeler cruising"],
        "correct_option_index": 0,
        "explanation": "The rightmost lane is reserved for overtaking; drivers should return to the left/middle lane once the overtake is safely completed.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 5",
    },
    {
        "topic_slug": "left-hand-traffic-lane-discipline",
        "difficulty": "intermediate",
        "question_text": "Before changing lanes, what sequence should a driver follow?",
        "options": ["Check mirrors, signal early, check blind spot, then steer smoothly", "Steer first, then turn on indicator", "Honk and swerve quickly", "Brake hard before signaling"],
        "correct_option_index": 0,
        "explanation": "The Mirror-Signal-Blind Spot-Maneuver routine prevents sideswipe collisions with vehicles in adjacent lanes.",
        "source_reference": "DriveX Curated Driving Curriculum",
    },
    # Topic 5: Overtaking & Safe Lane Changes
    {
        "topic_slug": "overtaking-safe-lane-changes",
        "difficulty": "beginner",
        "question_text": "From which side should you normally overtake another moving vehicle in India?",
        "options": ["From the right side", "From the left side", "From the paved shoulder", "Either side at high speed"],
        "correct_option_index": 0,
        "explanation": "In India, overtaking is done from the right side, except when the vehicle ahead has signaled and moved to turn right.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 12",
    },
    {
        "topic_slug": "overtaking-safe-lane-changes",
        "difficulty": "intermediate",
        "question_text": "Where is overtaking strictly prohibited?",
        "options": ["At blind curves, hill crests, junctions, zebra crossings, and across solid lines", "On straight divided highways with clear view", "When the center line is broken white", "During daytime on wide roads"],
        "correct_option_index": 0,
        "explanation": "Overtaking where forward sight distance is restricted or where pedestrians/cross-traffic may appear is hazardous and prohibited.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017 — Reg. 12",
    },
    {
        "topic_slug": "overtaking-safe-lane-changes",
        "difficulty": "advanced",
        "question_text": "When is it safe to return to the left lane after overtaking a vehicle?",
        "options": ["When you can see the overtaken vehicle clearly in your interior rear-view mirror", "Immediately as your front bumper passes its door", "Without using the left indicator", "Only after 500 meters"],
        "correct_option_index": 0,
        "explanation": "Waiting until the overtaken vehicle appears in the interior mirror ensures adequate safety margin before moving back left.",
        "source_reference": "DriveX Curated Driving Curriculum",
    },
    # Topic 6: Vehicle Controls & Manual Transmission
    {
        "topic_slug": "vehicle-controls-manual-transmission",
        "difficulty": "beginner",
        "question_text": "In a right-hand-drive manual car, what is the pedal order from left to right?",
        "options": ["Clutch, Brake, Accelerator", "Accelerator, Brake, Clutch", "Brake, Clutch, Accelerator", "Clutch, Accelerator, Brake"],
        "correct_option_index": 0,
        "explanation": "All standard manual cars follow the C-B-A order from left to right: Clutch (left foot), Brake and Accelerator (right foot).",
        "source_reference": "DriveX Curated Driving Curriculum — Module 2",
    },
    {
        "topic_slug": "vehicle-controls-manual-transmission",
        "difficulty": "beginner",
        "question_text": "Which gear should you normally select to move a manual car from a complete standstill?",
        "options": ["1st gear", "3rd gear", "4th gear", "Reverse gear"],
        "correct_option_index": 0,
        "explanation": "1st gear provides the highest torque to smoothly overcome inertia from standstill without stalling.",
        "source_reference": "DriveX Curated Driving Curriculum — Module 2",
    },
    {
        "topic_slug": "vehicle-controls-manual-transmission",
        "difficulty": "intermediate",
        "question_text": "Why should you avoid resting your foot on the clutch pedal while driving ('riding the clutch')?",
        "options": ["It causes premature clutch plate wear and overheating", "It improves fuel efficiency", "It increases braking power", "It cools down the engine"],
        "correct_option_index": 0,
        "explanation": "Light pressure on the clutch pedal partially disengages the pressure plate, causing friction wear and heat buildup.",
        "source_reference": "DriveX Curated Driving Curriculum — Module 2",
    },
    # Topic 7: Hill Starts
    {
        "topic_slug": "hill-starts",
        "difficulty": "beginner",
        "question_text": "What is the 'biting point' of a clutch during a hill start?",
        "options": ["The point where the clutch plates begin to engage and hold/pull the car", "Pressing the clutch all the way to the floor", "Releasing the clutch suddenly in neutral", "Applying the footbrake fully"],
        "correct_option_index": 0,
        "explanation": "At the biting point, engine power begins transferring to the wheels, preventing backward rollback when releasing the brake.",
        "source_reference": "DriveX Curated Driving Curriculum — Module 3",
    },
    {
        "topic_slug": "hill-starts",
        "difficulty": "intermediate",
        "question_text": "What happens if you release the brake on a steep uphill slope before reaching the clutch biting point?",
        "options": ["The vehicle will roll backwards", "The vehicle will accelerate uphill", "The headlights turn off", "The car shifts into 2nd gear automatically"],
        "correct_option_index": 0,
        "explanation": "Without engine drive at the biting point, gravity pulls the vehicle backwards once the brake is released.",
        "source_reference": "DriveX Curated Driving Curriculum — Module 3",
    },
    {
        "topic_slug": "hill-starts",
        "difficulty": "advanced",
        "question_text": "Why is using the handbrake helpful for beginners performing a steep hill start?",
        "options": ["It holds the car stationary while the right foot smoothly applies gentle throttle", "It locks the steering wheel", "It engages 2nd gear automatically", "It disables the clutch"],
        "correct_option_index": 0,
        "explanation": "Using the handbrake frees the right foot to coordinate throttle with the left foot finding the biting point.",
        "source_reference": "DriveX Curated Driving Curriculum — Module 3",
    },
    # Topic 8: Parallel & Reverse Parking
    {
        "topic_slug": "parallel-reverse-parking",
        "difficulty": "beginner",
        "question_text": "What must you do before shifting into reverse gear?",
        "options": ["Bring the vehicle to a complete stop and check all mirrors and blind spots", "Shift while rolling forward", "Accelerate to 20 km/h", "Turn off the engine"],
        "correct_option_index": 0,
        "explanation": "Shifting into reverse while moving damages the gearbox; full observation ensures no pedestrians or obstacles are behind.",
        "source_reference": "DriveX Curated Driving Curriculum — Modules 4 & 5",
    },
    {
        "topic_slug": "parallel-reverse-parking",
        "difficulty": "intermediate",
        "question_text": "During parallel parking, why is keeping speed very slow essential?",
        "options": ["It gives time to judge distances and steer accurately without hitting adjacent cars", "It charges the battery faster", "It avoids using mirrors", "It skips counter-steering"],
        "correct_option_index": 0,
        "explanation": "Slow crawling speed allows precise steering corrections and immediate stopping if clearance is tight.",
        "source_reference": "DriveX Curated Driving Curriculum — Module 4",
    },
    {
        "topic_slug": "parallel-reverse-parking",
        "difficulty": "intermediate",
        "question_text": "When reversing into a perpendicular bay, what should you watch for besides the rear bumper?",
        "options": ["Front bumper swing-out toward neighboring parked vehicles", "Only the speedometer", "Only the front windshield", "Roof height only"],
        "correct_option_index": 0,
        "explanation": "When steering in reverse, the front of the car swings outward in the opposite direction and can clip adjacent cars.",
        "source_reference": "DriveX Curated Driving Curriculum — Module 5",
    },
    # Topic 9: Defensive Driving
    {
        "topic_slug": "defensive-driving",
        "difficulty": "beginner",
        "question_text": "What is the minimum recommended following gap in dry weather using the time rule?",
        "options": ["At least 2 seconds behind the vehicle ahead", "Less than 0.5 seconds", "1 meter regardless of speed", "10 seconds in city traffic"],
        "correct_option_index": 0,
        "explanation": "A 2-second gap gives adequate reaction and braking time at any speed; double it to 4+ seconds in rain or poor visibility.",
        "source_reference": "MoRTH Road Safety Guidelines",
    },
    {
        "topic_slug": "defensive-driving",
        "difficulty": "intermediate",
        "question_text": "At night, what should you do when another vehicle approaches from the opposite direction?",
        "options": ["Switch headlights from high beam to low (dipped) beam", "Flash high beam continuously", "Turn off all headlights", "Turn on hazard lights"],
        "correct_option_index": 0,
        "explanation": "High beams dazzle oncoming drivers and temporarily blind them; dipping to low beam keeps both drivers safe.",
        "source_reference": "Motor Vehicles (Driving) Regulations, 2017",
    },
    {
        "topic_slug": "defensive-driving",
        "difficulty": "advanced",
        "question_text": "If your car begins to hydroplane on a waterlogged Indian road during monsoon, what is the safest response?",
        "options": ["Ease off the accelerator gently, hold the steering straight, and avoid sudden braking", "Slam the brakes hard and yank the steering wheel", "Shift into reverse immediately", "Accelerate harder"],
        "correct_option_index": 0,
        "explanation": "Sudden braking or sharp steering during hydroplaning causes a skid; easing off throttle lets tyres regain road contact.",
        "source_reference": "MoRTH Road Safety Guidelines",
    },
    # Topic 10: Basic Vehicle Maintenance
    {
        "topic_slug": "basic-vehicle-maintenance",
        "difficulty": "beginner",
        "question_text": "Which four documents must be carried (physical or DigiLocker/mParivahan) when driving in India?",
        "options": ["Driving Licence, Registration Certificate (RC), Insurance, and PUC Certificate", "Passport, Voter ID, PAN card, and Bank Statement", "Only the car invoice", "Only a Learner's Licence without L-plates"],
        "correct_option_index": 0,
        "explanation": "Under CMVR and the Motor Vehicles Act, drivers must carry valid DL, RC, Insurance, and Pollution Under Control (PUC) certificates.",
        "source_reference": "Central Motor Vehicles Rules (CMVR)",
    },
    {
        "topic_slug": "basic-vehicle-maintenance",
        "difficulty": "intermediate",
        "question_text": "When is it safe to check and open the engine radiator/coolant cap?",
        "options": ["Only when the engine is completely cool", "Immediately after a highway drive", "While the engine is idling at 3000 RPM", "When steam is coming out"],
        "correct_option_index": 0,
        "explanation": "A hot cooling system is pressurized; opening the cap while hot can spray boiling coolant and cause severe burns.",
        "source_reference": "DriveX Maintenance Guide",
    },
    {
        "topic_slug": "basic-vehicle-maintenance",
        "difficulty": "intermediate",
        "question_text": "What does an illuminated red battery warning symbol while the engine is running usually indicate?",
        "options": ["A charging system fault (alternator/belt/battery) needing prompt inspection", "Tyre pressure is optimal", "Fuel tank is full", "Air conditioning is on"],
        "correct_option_index": 0,
        "explanation": "A red battery warning while driving means the battery is not being charged by the alternator and the car may stall once the battery drains.",
        "source_reference": "DriveX Maintenance Guide",
    },
]
