from src.narrative_engine.model.action import Action
from src.narrative_engine.model.narrativeState import NarrativeState
from src.narrative_engine.getting_started.comparison import Comparison
from src.narrative_engine.getting_started.operation import Operation
from src.narrative_engine.model.condition import Condition, ConditionOr, ConditionAnd

class AlloyGenerator:

    def __init__(
        self,
        initial_state: NarrativeState,
        actions: list[Action]
    ):
        self.initial_state = initial_state
        self.actions = actions

    def generate_model(self) -> str:
        final_model = []
        final_model.append(self.generate_characters())
        final_model.append(self.generate_location())
        final_model.append(self.generate_moods())
        final_model.append(self.generate_actions())
        final_model.append(self.generate_initial_state())
        final_model.append(self.generate_actions_obo())
        final_model.append(self.generate_trace())

        return "\n".join(final_model)

    def generate_characters(self) -> str:
        characters = self.initial_state.characters

        character_names = ", ".join(
            character.name.capitalize()
            for character in characters.values()
        )

        return f"""// ============================================
// 1. CHARACTER
// ============================================

abstract sig Character {{
    var condition: one Attributes,
    inventory: set Item,
    var location: one Location
}}

one sig {character_names} extends Character {{}}
"""

    def generate_location(self) -> str:
        characters = self.initial_state.characters

        items = set()

        for character in characters.values():
            for name, value in character.pockets.items():
                if value is True:
                    item_name = "".join(
                        word.capitalize()
                        for word in name.split()
                    )
                    items.add(item_name)

        items = ", ".join(sorted(items))

        attributes = set()

        for character in characters.values():
            for name, value in character.attributes.items():
                if isinstance(value, bool):
                    attributes.add(name + "isTrue")
                    attributes.add(name + "isFalse")

        attributes = ", ".join(sorted(attributes))

        locations = {self.initial_state.location}

        for action in self.actions:
            for effect in action.effects:
                if effect.path == "location":
                    locations.add(effect.value)

        locations = ", ".join(
            location.replace(" ", "")
            for location in sorted(locations)
        )

        return f"""// ============================================
// 2. ITEMS
// ============================================

abstract sig Item {{}}

one sig {items} extends Item {{}}


// ============================================
// 3. ATTRIBUTES
// ============================================

abstract sig Attributes {{}}

one sig {attributes} extends Attributes {{}}


// ============================================
// 4. LOCATION
// ============================================

abstract sig Location {{}}

one sig {locations} extends Location {{}}
"""

    def generate_moods(self) -> str:
        moods = self.initial_state.moods

        mood_declarations = []
        raise_mood_predicates = []
        lower_mood_predicates = []

        for name in moods.keys():

            mood_name = "".join(
                word.capitalize()
                for word in name.replace("_", " ").split()
            )

            minimum = mood_name + "Minimum"
            medium = mood_name + "Medium"
            maximum = mood_name + "Maximum"

            levels = f"{minimum} + {medium} + {maximum}"

            mood_declarations.extend([minimum, medium, maximum])

            raise_mood_predicates.append(f"""
pred raise{mood_name} {{

    ({minimum}.affected = Character
        and setMood[{medium}, {levels}])

    or

    ({medium}.affected = Character
        and setMood[{maximum}, {levels}])

    or

    ({maximum}.affected = Character
        and setMood[{maximum}, {levels}])
}}
""")

            lower_mood_predicates.append(f"""
pred lower{mood_name} {{

    ({maximum}.affected = Character
        and setMood[{medium}, {levels}])

    or

    ({medium}.affected = Character
        and setMood[{minimum}, {levels}])

    or

    ({minimum}.affected = Character
        and setMood[{minimum}, {levels}])
}}
""")

        moods_names = ", ".join(sorted(mood_declarations))

        raise_mood = "\n".join(raise_mood_predicates)
        lower_mood = "\n".join(lower_mood_predicates)

        return f"""// ============================================
// 5. MOOD
// ============================================

abstract sig Mood {{
    var affected: set Character
}}

one sig {moods_names} extends Mood {{}}

// ============================================
// 6. MOOD TRANSITIONS
// ============================================

pred setMood[m: Mood, levels: set Mood] {{

    // Activamos el nuevo nivel.
    m.affected' = Character

    // Desactivamos los otros niveles del mismo mood.
    all x: levels - m |
        no x.affected'

    // Conservamos los demás moods sin modificarlos.
    all x: Mood - levels |
        x.affected' = x.affected
}}

// Increase moods

{raise_mood}

// Decrease moods

{lower_mood}
"""


    def generate_actions(self) -> str:
        actions_list = set()
        for action in self.actions:
            action_name = "".join(
                word.capitalize()
                for word in action.name.split()
            )
            actions_list.add(action_name)

        actions_names = ", ".join(sorted(actions_list))
        return f"""// ============================================
// 7. ACTIONS
// ============================================

abstract sig Action {{
    var participants: set Character
}}

one sig {actions_names} extends Action {{}}
"""


    def generate_initial_state(self) -> str:
        characters = self.initial_state.characters
        moods = self.initial_state.moods

        initial_state = []

        for character in characters.values():
            character_name = character.name.capitalize()

            for name, value in character.attributes.items():
                if isinstance(value, bool):
                    attribute_value = "isTrue" if value else "isFalse"
                    initial_state.append(
                        f"{character_name}.condition = {name}{attribute_value}"
                    )

            inventory = [
                "".join(word.capitalize() for word in name.split())
                for name, value in character.pockets.items()
                if value is True
            ]

            if inventory:
                initial_state.append(
                    f"{character_name}.inventory = {' + '.join(sorted(inventory))}"
                )
            else:
                initial_state.append(
                    f"no {character_name}.inventory"
                )

            location = self.initial_state.location.replace(" ", "")
            initial_state.append(
                f"{character_name}.location = {location}"
            )

        for name, value in moods.items():
            mood_name = name.capitalize()

            if 0 <= value <= 40:
                level = "Minimum"
            elif 41 <= value <= 70:
                level = "Medium"
            elif 71 <= value <= 100:
                level = "Maximum"
            else:
                raise ValueError(f"Invalid mood value: {name} = {value}")

            initial_state.append(
                f"{mood_name}{level}.affected = Character"
            )

            for other_level in ["Minimum", "Medium", "Maximum"]:
                if other_level != level:
                    initial_state.append(
                        f"no {mood_name}{other_level}.affected"
                    )

        initial_state.append("no Action.participants")

        initial_state_text = "\n    ".join(initial_state)

        return f"""// ============================================
// 8. INITIAL STATE
// ============================================

pred init {{

    {initial_state_text}
}}
"""


    def generate_actions_obo(self) -> str:

        actions = []

        for action in self.actions:
            action_name = "".join(
                word.capitalize()
                for word in action.name.split()
            )

            preconditions = self.generate_preconditions(
                action.preconditions
            )

            participants = self.generate_participants(
                action
            )

            effects = self.generate_effects(
                action.effects,
                participants
            )

            frame_conditions = self.frame_condition(
                action,
                participants
            )

            actions.append(
                self.generate_action_predicate(
                    action_name,
                    preconditions,
                    effects,
                    participants,
                    frame_conditions
                )
            )

        return "\n\n".join(actions)


    def generate_preconditions(self, condition) -> str:

        if isinstance(condition, ConditionAnd):
            return " and\n".join(
                self.generate_preconditions(c)
                for c in condition.conditions
            )

        if isinstance(condition, ConditionOr):
            return " or\n".join(
                self.generate_preconditions(c)
                for c in condition.conditions
            )

        if isinstance(condition, Condition):
            if condition.path.startswith("moods."):

                mood_name = condition.path.split(".")[-1].capitalize()

                if condition.value <= 40:
                    level = "Minimum"

                elif condition.value <= 70:
                    level = "Medium"

                else:
                    level = "Maximum"

                return f"{mood_name}{level}.affected = Player"

            path = self.translate_path(condition.path)

            operators = {
                Comparison.EQUAL: "=",
                Comparison.NOT_EQUAL: "!=",
                Comparison.GREATER: ">",
                Comparison.GREATER_EQUAL: ">=",
                Comparison.LESS: "<",
                Comparison.LESS_EQUAL: "<="
            }

            operator = operators[condition.operator]

            value = self.translate_value(
                condition.path,
                condition.value
            )

        return f"{path} {operator} {value}"

        raise TypeError(
            f"Tipo de condición no soportado: {type(condition).__name__}"
        )

    
    def generate_effects(self, effects, participants: str) -> str:

        generated_effects = []

        for effect in effects:

            if effect.path.endswith(".effect.escaped"):
                continue

            path = self.translate_path(effect.path)

            if effect.operation == Operation.SET:

                value = self.translate_value(
                    effect.path,
                    effect.value
                )

                # Global location
                if effect.path == "location":

                    for character in participants.split(" + "):
                        generated_effects.append(
                            f"{character}.location' = {value}"
                        )

                else:
                    generated_effects.append(
                        f"{path}' = {value}"
                    )

            elif effect.operation == Operation.INCREMENT:

                mood_name = effect.path.split(".")[-1].capitalize()

                generated_effects.append(
                    f"raise{mood_name}"
                )

            elif effect.operation == Operation.DECREMENT:

                mood_name = effect.path.split(".")[-1].capitalize()

                generated_effects.append(
                    f"lower{mood_name}"
                )

            elif effect.operation == Operation.ADD:
                pass

            elif effect.operation == Operation.REMOVE:
                pass

            elif effect.operation == Operation.TOGGLE:
                pass

            else:
                raise ValueError(
                    f"Operación no soportada: {effect.operation}"
                )

        return "\n".join(generated_effects)

    def frame_condition(self, action, participants: str) -> str:

        unchanged_conditions = set()
        unchanged_locations = set()
        changed_moods = set()

        for effect in action.effects:

            parts = effect.path.split(".")

            # Characters whose condition changes
            if (
                len(parts) == 4
                and parts[0] == "characters"
                and parts[2] == "attributes"
            ):
                unchanged_conditions.add(parts[1].capitalize())

            # Characters whose location changes
            elif effect.path == "location":

                if participants != "none":
                    unchanged_locations.update(
                        participants.split(" + ")
                    )

            elif (
                len(parts) == 3
                and parts[0] == "characters"
                and parts[2] == "location"
            ):
                unchanged_locations.add(parts[1].capitalize())

            # Moods modified by the action
            elif (
                len(parts) == 2
                and parts[0] == "moods"
                and effect.operation in (
                    Operation.INCREMENT,
                    Operation.DECREMENT
                )
            ):
                mood_name = "".join(
                    word.capitalize()
                    for word in parts[1].replace("_", " ").split()
                )

                changed_moods.add(mood_name)

        frame_conditions = []

        # Character conditions
        condition_scope = "Character"

        if unchanged_conditions:
            excluded = " - ".join(sorted(unchanged_conditions))
            condition_scope += f" - {excluded}"

        frame_conditions.append(
            f"all c: {condition_scope} | \n"
            f"    c.condition' = c.condition"
        )

        # Character locations
        location_scope = "Character"

        if unchanged_locations:
            excluded = " - ".join(sorted(unchanged_locations))
            location_scope += f" - {excluded}"

        frame_conditions.append(
            f"all c: {location_scope} | \n"
            f"    c.location' = c.location"
        )

        # Moods
        mood_scope = "Mood"

        if changed_moods:

            excluded_moods = []

            for mood in sorted(changed_moods):
                excluded_moods.extend([
                    f"{mood}Minimum",
                    f"{mood}Medium",
                    f"{mood}Maximum"
                ])

            mood_scope += " - (" + " + ".join(excluded_moods) + ")"

        frame_conditions.append(
            f"all m: {mood_scope} | \n"
            f"    m.affected' = m.affected"
        )

        return "\n\n".join(frame_conditions)

    def translate_path(self, path: str) -> str:

        parts = path.split(".")

        # Character attributes
        if (
            len(parts) == 4
            and parts[0] == "characters"
            and parts[2] == "attributes"
        ):
            character = parts[1].capitalize()
            return f"{character}.condition"

        # Character effects
        if (
            len(parts) == 4
            and parts[0] == "characters"
            and parts[2] == "effect"
        ):
            character = parts[1].capitalize()
            return f"{character}.{parts[3]}"

        # Character pockets
        if (
            len(parts) == 4
            and parts[0] == "characters"
            and parts[2] == "pockets"
        ):
            character = parts[1].capitalize()
            item = "".join(
                word.capitalize()
                for word in parts[3].replace("_", " ").split()
            )

            return f"{character}.{item}"

        # Character location
        if (
            len(parts) == 3
            and parts[0] == "characters"
            and parts[2] == "location"
        ):
            character = parts[1].capitalize()
            return f"{character}.location"

        # Moods
        if len(parts) == 2 and parts[0] == "moods":
            mood = parts[1].capitalize()
            return f"moods.{mood}"

        # Global location
        if path == "location":
            return "location"

        raise ValueError(
            f"No se puede traducir la ruta a Alloy: {path}"
        )


    def translate_value(self, path: str, value) -> str:

        parts = path.split(".")

        # Boolean character attributes
        if (
            len(parts) == 4
            and parts[0] == "characters"
            and parts[2] == "attributes"
            and isinstance(value, bool)
        ):
            attribute = parts[3]

            attribute_value = "True" if value else "False"

            return f"{attribute}is{attribute_value}"

        # String values
        if isinstance(value, str):
            return "".join(
                word.capitalize()
                for word in value.replace("_", " ").split()
            )

        # Numeric values
        if isinstance(value, (int, float)):
            return str(value)

        raise ValueError(
            f"No se puede traducir el valor a Alloy: {value}"
        )


    def generate_participants(self, action) -> str:

        participants = set()

        for effect in action.effects:

            path = effect.path.split(".")

            if len(path) >= 2 and path[0] == "characters":
                participants.add(path[1].capitalize())
 
        return " + ".join(sorted(participants)) if participants else "none"


    def generate_action_predicate(
        self,
        action_name: str,
        preconditions: str,
        effects: str,
        participants: str,
        frame_conditions: str
    ) -> str:

        return f"""
pred {action_name} {{

    // Preconditions
    {preconditions}

    // Effects
    {effects}

    // Frame conditions
    {frame_conditions}

    // Participants
    {action_name}.participants' = {participants}

    all a: Action - {action_name} |
        no a.participants'
}}
"""


    def generate_trace(self) -> str:

        actions_names = [
            "".join(word.capitalize() for word in action.name.split())
            for action in self.actions
        ]

        actions_names.extend(["stutter"])

        actions = "\n        or\n".join(actions_names)

        return f"""// ============================================
// STUTTER
// ============================================

pred stutter {{

    all c: Character |
        c.condition' = c.condition

    all c: Character |
        c.location' = c.location

    all m: Mood |
        m.affected' = m.affected

    all a: Action |
        a.participants' = a.participants
}}


// ============================================
// TRANSITION FUNCTION
// ============================================

pred step {{

    {actions}
}}


// ============================================
// TEMPORAL EXECUTION
// ============================================

pred trace {{

    init

    always step
}}
"""

    def generate_command(
        self,
        action: Action,
        action_trace: list[Action]
    ) -> tuple[str, list[Action]]:

        # Incorporamos la nueva acción al historial
        updated_trace = action_trace + [action]

        # Traducimos los nombres de las acciones a Alloy
        action_names = [
            "".join(
                word.capitalize()
                for word in previous_action.name.split()
            )
            for previous_action in updated_trace
        ]

        # Construimos la expresión temporal
        formula = action_names[-1]

        for action_name in reversed(action_names[:-1]):

            if " and after eventually " in formula:
                formula = (
                    f"{action_name} and after eventually ({formula})"
                )
            else:
                formula = (
                    f"{action_name} and after eventually {formula}"
                )

        if len(action_names) == 1:
            temporal_expression = f"eventually {formula}"
        else:
            temporal_expression = f"eventually ({formula})"

        command = f"""
run {{
    trace
    {temporal_expression}
}} for 5 but 5..8 steps
"""

        return command, updated_trace