export interface DemoKeyframe {
  t: number; // seconds
  x: number;
  z: number;
  heading: number;
  steer: number;
  speed: number;
  gear: number;
  brake: boolean;
  clutch: number; // 0..1 (1 = pressed, 0.45 = biting point)
  throttle: number; // 0..1
  indicator: "none" | "left" | "right";
  signalPhase?: "red" | "yellow" | "green";
  stepLabel: string;
}

export interface LessonInstructionStep {
  title: string;
  detail: string;
  whyImportant?: string;
  requiredControl: string;
  expectedAction: string;
}

export interface LessonGuide {
  scenario: string;
  whatYouLearn: string;
  whyImportant: string;
  controlsToUse: string[];
  steps: LessonInstructionStep[];
  commonMistakes: string[];
  successCriteria: string;
  demoDurationSec: number;
  demoKeyframes: DemoKeyframe[];
}

export const LESSON_GUIDES: Record<string, LessonGuide> = {
  basic_controls: {
    scenario: "basic_controls",
    whatYouLearn: "How to keep left in Indian traffic, select 1st gear, accelerate smoothly, steer around markers, and stop cleanly.",
    whyImportant: "Smooth pedal and steering control keeps you predictable on busy Indian roads.",
    controlsToUse: ["1: 1st Gear", "W / Up: Accelerate", "A / D: Steer Left / Right", "S / Down: Brake"],
    steps: [
      { title: "Select 1st Gear", detail: "Press 1 to engage first gear while keeping left.", requiredControl: "Key 1", expectedAction: "gear_1" },
      { title: "Accelerate Smoothly", detail: "Hold W gently to move forward in the left lane.", requiredControl: "W / Up", expectedAction: "accelerate_smooth" },
      { title: "Steer Around Chicane", detail: "Use A and D to steer smoothly around the training cones.", requiredControl: "A / D", expectedAction: "steer_left" },
      { title: "Stop Inside Finish Box", detail: "Apply progressive braking (S) to halt cleanly inside the green box.", requiredControl: "S / Down", expectedAction: "brake_pressed" },
    ],
    commonMistakes: ["Sudden full-throttle starts", "Last-second harsh braking", "Crossing road edges"],
    successCriteria: "Complete all 4 steps inside road boundaries and score 60/100 or higher.",
    demoDurationSec: 12,
    demoKeyframes: [
      { t: 0, x: -2.2, z: 0, heading: 0, steer: 0, speed: 0, gear: 1, brake: true, clutch: 1, throttle: 0, indicator: "none", stepLabel: "1. Start in the left lane with 1st gear selected" },
      { t: 3, x: -1.8, z: -8, heading: 0, steer: 0, speed: 5, gear: 1, brake: false, clutch: 0, throttle: 0.45, indicator: "none", stepLabel: "2. Accelerate smoothly in the left lane" },
      { t: 6, x: 0.2, z: -17, heading: -0.2, steer: -0.3, speed: 5.5, gear: 1, brake: false, clutch: 0, throttle: 0.4, indicator: "right", stepLabel: "3. Steer smoothly around the chicane cones" },
      { t: 9, x: -2.0, z: -29, heading: 0.12, steer: 0.25, speed: 4.5, gear: 1, brake: false, clutch: 0, throttle: 0.3, indicator: "left", stepLabel: "4. Return to the left lane approaching the finish box" },
      { t: 12, x: -2.2, z: -36, heading: 0, steer: 0, speed: 0, gear: 1, brake: true, clutch: 0.9, throttle: 0, indicator: "none", stepLabel: "5. Brake progressively to stop inside the green box" },
    ],
  },

  clutch_and_gears: {
    scenario: "clutch_and_gears",
    whatYouLearn: "Manual transmission mastery: Neutral -> Clutch -> 1st Gear -> Biting Point -> 2nd & 3rd Gear -> Safe Downshift -> Neutral.",
    whyImportant: "Matching gear to road speed prevents engine stalling, lugging, and jerky shifts.",
    controlsToUse: ["0: Neutral", "Q: Clutch", "1 / 2 / 3: Gears", "W / S: Throttle / Brake"],
    steps: [
      { title: "Start in Neutral", detail: "Press 0 to verify Neutral before engaging a gear.", whyImportant: "Prevents unexpected lurching on startup.", requiredControl: "Key 0", expectedAction: "gear_neutral" },
      { title: "Press Clutch & Select 1st", detail: "Hold Q (clutch) and press 1 to engage 1st gear.", requiredControl: "Q + Key 1", expectedAction: "gear_1" },
      { title: "Find Biting Point & Move Off", detail: "Ease clutch with gentle W throttle to pull away smoothly.", requiredControl: "Q + W", expectedAction: "clutch_bite_reached" },
      { title: "Accelerate & Shift to 2nd", detail: "Above ~12 km/h, press 2 to shift into 2nd gear.", requiredControl: "Key 2", expectedAction: "gear_2" },
      { title: "Cruise & Shift to 3rd", detail: "Above ~22 km/h, press 3 to cruise smoothly in 3rd gear.", requiredControl: "Key 3", expectedAction: "gear_3" },
      { title: "Brake, Downshift & Neutral", detail: "Brake (S) into the amber stop zone and return to Neutral (0).", requiredControl: "S then Key 0", expectedAction: "brake_pressed" },
    ],
    commonMistakes: ["Shifting to 2nd/3rd at near-zero speed (engine stall)", "Over-revving in 1st gear (gear mismatch)"],
    successCriteria: "Progress smoothly through gears without stalling and stop safely in Neutral.",
    demoDurationSec: 15,
    demoKeyframes: [
      { t: 0, x: -2.2, z: 0, heading: 0, steer: 0, speed: 0, gear: 0, brake: true, clutch: 1, throttle: 0, indicator: "none", stepLabel: "1. Stationary in Neutral (N) with brake & clutch pressed" },
      { t: 2.5, x: -2.2, z: -2, heading: 0, steer: 0, speed: 2, gear: 1, brake: false, clutch: 0.45, throttle: 0.35, indicator: "none", stepLabel: "2. Select 1st gear and lift clutch to biting point (45%)" },
      { t: 5.5, x: -2.2, z: -14, heading: 0, steer: 0, speed: 5.2, gear: 2, brake: false, clutch: 0.8, throttle: 0.5, indicator: "none", stepLabel: "3. Shift to 2nd gear as speed rises past 12 km/h" },
      { t: 9.5, x: -2.2, z: -32, heading: 0, steer: 0, speed: 8.5, gear: 3, brake: false, clutch: 0.8, throttle: 0.55, indicator: "none", stepLabel: "4. Shift to 3rd gear in the 30+ km/h proving zone" },
      { t: 12.5, x: -2.2, z: -48, heading: 0, steer: 0, speed: 3.5, gear: 2, brake: true, clutch: 0.7, throttle: 0, indicator: "none", stepLabel: "5. Brake smoothly and downshift as speed drops" },
      { t: 15, x: -2.2, z: -56, heading: 0, steer: 0, speed: 0, gear: 0, brake: true, clutch: 1, throttle: 0, indicator: "none", stepLabel: "6. Stop inside the amber zone and return to Neutral (N)" },
    ],
  },

  hill_start: {
    scenario: "hill_start",
    whatYouLearn: "How to stop on an incline, coordinate brake, clutch biting point, and accelerator, and pull away without rolling back.",
    whyImportant: "Prevents rolling backwards into vehicles behind you on flyovers and hills.",
    controlsToUse: ["S / Space: Brake / Handbrake", "1: 1st Gear", "Q + W: Biting Point + Gas"],
    steps: [
      { title: "Stop Safely on Incline", detail: "Drive onto the ramp and hold S (or Space) to keep the car stationary.", requiredControl: "S / Space", expectedAction: "brake_pressed" },
      { title: "Select 1st Gear", detail: "Confirm 1st gear (press 1) while holding the brake.", requiredControl: "Key 1", expectedAction: "gear_1" },
      { title: "Find Clutch Biting Point", detail: "Hold Q (clutch) and apply gentle W throttle until the car holds on the slope.", requiredControl: "Q + W", expectedAction: "clutch_bite_reached" },
      { title: "Climb Smoothly Uphill", detail: "Release handbrake (Space) and apply steady W throttle to crest the hill without rollback.", requiredControl: "W / Up", expectedAction: "accelerate_smooth" },
    ],
    commonMistakes: ["Releasing brake before finding the biting point (rollback)", "Excessive revving while slipping clutch"],
    successCriteria: "Climb past the hilltop without rolling backwards.",
    demoDurationSec: 14,
    demoKeyframes: [
      { t: 0, x: -2.0, z: -3, heading: 0, steer: 0, speed: 3, gear: 1, brake: false, clutch: 0, throttle: 0.4, indicator: "none", stepLabel: "1. Approach and climb onto the inclined ramp" },
      { t: 3, x: -2.0, z: -11, heading: 0, steer: 0, speed: 0, gear: 1, brake: true, clutch: 1, throttle: 0, indicator: "none", stepLabel: "2. Stop at the yellow slope line and hold brake" },
      { t: 6.5, x: -2.0, z: -11, heading: 0, steer: 0, speed: 0, gear: 1, brake: true, clutch: 0.45, throttle: 0.35, indicator: "none", stepLabel: "3. Lift clutch to biting point (45%) + gentle throttle" },
      { t: 10, x: -2.0, z: -18, heading: 0, steer: 0, speed: 3.8, gear: 1, brake: false, clutch: 0, throttle: 0.55, indicator: "none", stepLabel: "4. Release brake and climb smoothly without rolling back" },
      { t: 14, x: -2.0, z: -32, heading: 0, steer: 0, speed: 4.5, gear: 1, brake: false, clutch: 0, throttle: 0.45, indicator: "none", stepLabel: "5. Reach the hilltop crest safely" },
    ],
  },

  parallel_parking: {
    scenario: "parallel_parking",
    whatYouLearn: "How to parallel park on the left curbside between two parked vehicles under Indian LHT conditions.",
    whyImportant: "Essential for tight urban Indian street parking without scraping adjacent vehicles.",
    controlsToUse: ["5: Reverse Gear", "W / Up: Move", "A / D: Steer Left / Right", "S / Down: Brake"],
    steps: [
      { title: "Select Reverse Gear", detail: "Pull alongside the front parked car and press 5 for Reverse.", requiredControl: "Key 5", expectedAction: "gear_reverse" },
      { title: "Reverse Toward Left Curb", detail: "Reverse slowly while steering left (A) into the parallel bay.", requiredControl: "A + W", expectedAction: "steer_right" },
      { title: "Counter-Steer & Align", detail: "Counter-steer right (D) to straighten parallel to the left curb and stop inside the bay.", requiredControl: "D + S", expectedAction: "park_aligned" },
    ],
    commonMistakes: ["Reversing too fast", "Hitting front or rear parked vehicles", "Stopping outside the bay"],
    successCriteria: "Enter the left curbside bay cleanly with zero collisions.",
    demoDurationSec: 14,
    demoKeyframes: [
      { t: 0, x: -0.4, z: -12, heading: 0, steer: 0, speed: 0, gear: -1, brake: true, clutch: 1, throttle: 0, indicator: "left", stepLabel: "1. Pull beside front parked car on the left and select Reverse (5)" },
      { t: 4.5, x: -1.6, z: -16.5, heading: -0.4, steer: 0.5, speed: -2.2, gear: -1, brake: false, clutch: 0.3, throttle: 0.25, indicator: "left", stepLabel: "2. Reverse slowly while steering toward the left curb" },
      { t: 9.5, x: -2.9, z: -21, heading: -0.15, steer: -0.5, speed: -1.8, gear: -1, brake: false, clutch: 0.3, throttle: 0.2, indicator: "left", stepLabel: "3. Counter-steer to straighten parallel to the curb" },
      { t: 14, x: -3.1, z: -22.2, heading: 0, steer: 0, speed: 0, gear: -1, brake: true, clutch: 1, throttle: 0, indicator: "none", stepLabel: "4. Centered inside the parallel bay with safe clearance" },
    ],
  },

  reverse_parking: {
    scenario: "reverse_parking",
    whatYouLearn: "How to reverse cleanly into a left-side perpendicular bay using mirror awareness.",
    whyImportant: "Allows safer forward exit into traffic when leaving a parking lot.",
    controlsToUse: ["5: Reverse Gear", "W / Up: Reverse Slowly", "A / D: Steer", "S / Down: Brake"],
    steps: [
      { title: "Select Reverse Gear", detail: "Press 5 to engage Reverse gear.", requiredControl: "Key 5", expectedAction: "gear_reverse" },
      { title: "Reverse & Center in Bay", detail: "Reverse slowly into the left perpendicular bay and stop before the yellow wheel-stop.", requiredControl: "W + A/D + S", expectedAction: "park_aligned" },
    ],
    commonMistakes: ["Clipping adjacent parked cars", "Hitting the rear yellow barrier"],
    successCriteria: "Stop centered inside the perpendicular bay with zero collisions.",
    demoDurationSec: 12,
    demoKeyframes: [
      { t: 0, x: 2.2, z: -14, heading: 0.45, steer: 0, speed: 0, gear: -1, brake: true, clutch: 1, throttle: 0, indicator: "left", stepLabel: "1. Position slightly right and select Reverse (5)" },
      { t: 4.5, x: -1.0, z: -20, heading: 1.15, steer: 0.5, speed: -2.2, gear: -1, brake: false, clutch: 0.3, throttle: 0.25, indicator: "left", stepLabel: "2. Steer smoothly into the left perpendicular bay" },
      { t: 9, x: -3.5, z: -22, heading: 1.57, steer: 0, speed: -1.5, gear: -1, brake: false, clutch: 0.4, throttle: 0.15, indicator: "none", stepLabel: "3. Straighten wheels and check rear clearance" },
      { t: 12, x: -4.2, z: -22, heading: 1.57, steer: 0, speed: 0, gear: -1, brake: true, clutch: 1, throttle: 0, indicator: "none", stepLabel: "4. Stop cleanly before the yellow rear barrier" },
    ],
  },

  traffic_signals: {
    scenario: "traffic_signals",
    whatYouLearn: "How to obey Indian traffic signals, stop behind the white stop line before the zebra crossing, and proceed on green.",
    whyImportant: "Protects pedestrians on zebra crossings and prevents intersection crashes.",
    controlsToUse: ["W / Up: Approach", "S / Down: Stop Before White Line"],
    steps: [
      { title: "Stop Behind White Line", detail: "Keep left and stop behind the white line before the zebra crossing while RED.", requiredControl: "S / Down", expectedAction: "stop_at_line" },
      { title: "Proceed on Green", detail: "Wait for GREEN, check the junction, and accelerate smoothly across.", requiredControl: "W / Up", expectedAction: "accelerate_smooth" },
    ],
    commonMistakes: ["Stopping on top of the zebra crossing", "Crossing on red or amber"],
    successCriteria: "Stop behind the white line on red and clear the junction on green.",
    demoDurationSec: 12,
    demoKeyframes: [
      { t: 0, x: -2.2, z: -4, heading: 0, steer: 0, speed: 4.5, gear: 1, brake: false, clutch: 0, throttle: 0.4, indicator: "none", signalPhase: "red", stepLabel: "1. Approach the junction in the left lane on RED" },
      { t: 4, x: -2.2, z: -18.5, heading: 0, steer: 0, speed: 0, gear: 1, brake: true, clutch: 1, throttle: 0, indicator: "none", signalPhase: "red", stepLabel: "2. Stop completely behind the white stop line" },
      { t: 6.5, x: -2.2, z: -18.5, heading: 0, steer: 0, speed: 0, gear: 1, brake: true, clutch: 0.7, throttle: 0, indicator: "none", signalPhase: "yellow", stepLabel: "3. Hold position as signal prepares to change" },
      { t: 8.5, x: -2.2, z: -22, heading: 0, steer: 0, speed: 4, gear: 1, brake: false, clutch: 0, throttle: 0.45, indicator: "none", signalPhase: "green", stepLabel: "4. Light is GREEN — scan junction and proceed" },
      { t: 12, x: -2.2, z: -36, heading: 0, steer: 0, speed: 6, gear: 2, brake: false, clutch: 0, throttle: 0.5, indicator: "none", signalPhase: "green", stepLabel: "5. Clear the intersection safely in the left lane" },
    ],
  },

  lane_discipline: {
    scenario: "lane_discipline",
    whatYouLearn: "Indian Keep-Left rule, mirror & blind-spot checks, signalling before changing lanes, and safe clearance around two-wheelers.",
    whyImportant: "Under India's Motor Vehicles (Driving) Regulations 2017, keeping left and signalling lane changes prevents sideswipes with scooters and cars.",
    controlsToUse: ["M: Mirror Check", "B: Blind Spot", "I: Indicator", "A / D: Steer"],
    steps: [
      { title: "Check Mirrors & Blind Spot", detail: "Press M (mirrors) and B (blind spot) before leaving the left lane.", requiredControl: "M + B", expectedAction: "mirror_check" },
      { title: "Signal Before Moving", detail: "Press I to activate your indicator before passing the slower scooter.", requiredControl: "Key I", expectedAction: "indicator_on" },
      { title: "Change Lane Smoothly", detail: "Steer smoothly right/left around the scooter and return to the left lane.", requiredControl: "D / A + W", expectedAction: "steer_left" },
    ],
    commonMistakes: ["Swerving without signalling (Key I)", "Passing too close to two-wheelers", "Hogging the right lane unnecessarily"],
    successCriteria: "Check mirrors, signal, pass the scooter with safe clearance, and keep left.",
    demoDurationSec: 12,
    demoKeyframes: [
      { t: 0, x: -2.2, z: -2, heading: 0, steer: 0, speed: 5, gear: 2, brake: false, clutch: 0, throttle: 0.45, indicator: "none", stepLabel: "1. Drive centered in the left lane (Keep Left)" },
      { t: 3, x: -2.2, z: -10, heading: 0, steer: 0, speed: 4.5, gear: 2, brake: false, clutch: 0, throttle: 0.4, indicator: "right", stepLabel: "2. Spot scooter ahead — check mirrors, blind spot, and signal right" },
      { t: 6.5, x: 1.4, z: -20, heading: -0.1, steer: -0.15, speed: 5.5, gear: 2, brake: false, clutch: 0, throttle: 0.45, indicator: "right", stepLabel: "3. Pass the two-wheeler with generous lateral clearance" },
      { t: 10, x: -2.2, z: -34, heading: 0.12, steer: 0.2, speed: 5.5, gear: 2, brake: false, clutch: 0, throttle: 0.45, indicator: "left", stepLabel: "4. Signal left and return smoothly to the left lane" },
      { t: 12, x: -2.2, z: -42, heading: 0, steer: 0, speed: 5.5, gear: 2, brake: false, clutch: 0, throttle: 0.45, indicator: "none", stepLabel: "5. Cancel indicator and maintain left-lane discipline" },
    ],
  },

  roundabouts: {
    scenario: "roundabouts",
    whatYouLearn: "Indian clockwise roundabout navigation: slow on entry, yield to traffic circulating from your right, and signal left to exit.",
    whyImportant: "In India, traffic inside a roundabout flows clockwise and has right-of-way over entering vehicles.",
    controlsToUse: ["S / Down: Slow Before Entry", "I: Signal Left Exit", "A / D: Navigate Circle"],
    steps: [
      { title: "Slow & Yield to Right", detail: "Brake (S) before the entry line and yield to circulating traffic coming from your right.", requiredControl: "S / Down", expectedAction: "brake_pressed" },
      { title: "Circulate Clockwise & Exit", detail: "Enter left, curve clockwise around the island, signal left (I), and exit safely.", requiredControl: "A/D + I + W", expectedAction: "roundabout_exit" },
    ],
    commonMistakes: ["Entering too fast without yielding", "Going counter-clockwise (wrong way)", "Driving onto the central island"],
    successCriteria: "Yield at entry, circulate clockwise without collisions, and exit cleanly.",
    demoDurationSec: 14,
    demoKeyframes: [
      { t: 0, x: -1.8, z: -2, heading: 0, steer: 0, speed: 4.5, gear: 2, brake: false, clutch: 0, throttle: 0.4, indicator: "none", stepLabel: "1. Approach roundabout in the left lane" },
      { t: 3, x: -1.8, z: -12, heading: 0, steer: 0, speed: 1.0, gear: 1, brake: true, clutch: 0.5, throttle: 0, indicator: "none", stepLabel: "2. Brake at entry and yield to traffic on your right" },
      { t: 7, x: -6.2, z: -22, heading: 0.9, steer: 0.4, speed: 4.0, gear: 1, brake: false, clutch: 0, throttle: 0.4, indicator: "none", stepLabel: "3. Enter clockwise around the central island" },
      { t: 10.5, x: -3.4, z: -32, heading: -0.35, steer: -0.3, speed: 4.5, gear: 2, brake: false, clutch: 0, throttle: 0.45, indicator: "left", stepLabel: "4. Signal left before your exit arm" },
      { t: 14, x: -1.8, z: -42, heading: 0, steer: 0, speed: 5.5, gear: 2, brake: false, clutch: 0, throttle: 0.5, indicator: "none", stepLabel: "5. Exit cleanly into the left lane" },
    ],
  },

  overtaking_and_lane_changing: {
    scenario: "overtaking_and_lane_changing",
    whatYouLearn: "Indian right-side overtaking rule (MVR 2017): never overtake across solid lines or into oncoming traffic; overtake from the right when clear, then return left.",
    whyImportant: "Head-on collisions during unsafe overtaking are a leading cause of highway fatalities in India.",
    controlsToUse: ["M: Mirrors", "B: Blind Spot", "I: Right/Left Signal", "D / A: Overtake Right & Return Left"],
    steps: [
      { title: "Check Rear & Side Mirrors", detail: "Stay behind the slow auto-rickshaw in the solid-line zone and press M to check mirrors.", requiredControl: "Key M", expectedAction: "mirror_check" },
      { title: "Check Right Blind Spot", detail: "Press B to check your right blind spot before changing lanes.", requiredControl: "Key B", expectedAction: "blind_spot_check" },
      { title: "Signal Right", detail: "Wait past the solid yellow line, check oncoming traffic is clear, and press I to signal right.", requiredControl: "Key I", expectedAction: "indicator_on" },
      { title: "Overtake on the Right", detail: "Move right (D) into the broken-line overtaking zone and pass the auto-rickshaw safely.", requiredControl: "D + W", expectedAction: "overtake_right" },
      { title: "Return Left Safely", detail: "Once clear ahead of the auto-rickshaw, steer left (A) back into the left lane.", requiredControl: "A + W", expectedAction: "return_left" },
    ],
    commonMistakes: ["Overtaking across the solid yellow center line", "Moving right while an oncoming car is approaching", "Cutting back left too early before clearing the vehicle"],
    successCriteria: "Complete mirror & blind-spot checks, signal, overtake on the right only in the broken-line zone when clear, and return left.",
    demoDurationSec: 15,
    demoKeyframes: [
      { t: 0, x: -2.2, z: -2, heading: 0, steer: 0, speed: 3.8, gear: 2, brake: false, clutch: 0, throttle: 0.35, indicator: "none", stepLabel: "1. Follow the slow auto-rickshaw in the solid-line NO OVERTAKE zone" },
      { t: 4, x: -2.2, z: -15, heading: 0, steer: 0, speed: 3.5, gear: 2, brake: false, clutch: 0, throttle: 0.3, indicator: "right", stepLabel: "2. Enter broken-line zone — check mirrors, blind spot & oncoming traffic, signal right" },
      { t: 8, x: 2.0, z: -24, heading: -0.1, steer: -0.15, speed: 6.5, gear: 3, brake: false, clutch: 0, throttle: 0.6, indicator: "right", stepLabel: "3. Overtake cleanly on the RIGHT with safe lateral clearance" },
      { t: 12, x: -1.8, z: -38, heading: 0.14, steer: 0.2, speed: 6.0, gear: 3, brake: false, clutch: 0, throttle: 0.45, indicator: "left", stepLabel: "4. Signal left and return to the left lane once well clear" },
      { t: 15, x: -2.2, z: -48, heading: 0, steer: 0, speed: 5.5, gear: 3, brake: false, clutch: 0, throttle: 0.4, indicator: "none", stepLabel: "5. Resume safe left-lane cruising" },
    ],
  },
};
