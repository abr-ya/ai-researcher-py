## MODIFIED Requirements

### Requirement: Math Tutor responsive and accessible learner layout
The demo client SHALL present the learner home, workspace, help and completion views with a responsive and accessible layout using semantic controls, visible labels, keyboard focus, live status announcements and readable escaped equations, with a bounded chat dialogue and inputs/help reachable on phones. In an active exercise, the step form and help controls SHALL appear immediately after the remaining-message and hint counts and before the dialogue in reading order.

#### Scenario: Phone layout
- **WHEN** the learner views the Math Tutor flow at 320 px or 390 px width
- **THEN** the primary start action remains reachable, the step form and help controls appear between the remaining counts and bounded dialogue, the newest chat exchange remains readable, and equations and controls do not require horizontal scrolling

#### Scenario: Tablet and desktop layout
- **WHEN** the learner views the workspace at 768 px or desktop width
- **THEN** the equation, feedback, controls and timeline use the available width with readable typography and visible hierarchy

#### Scenario: Keyboard navigation
- **WHEN** the learner navigates with Tab, Enter and Space
- **THEN** every action is reachable and operable, focus is visible, and the active control is identifiable without color alone

#### Scenario: Status and errors are announced
- **WHEN** loading, pending, feedback, recovery or error state changes
- **THEN** the interface exposes a readable status or alert region and does not rely on color alone to communicate the state
