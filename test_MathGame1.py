import asyncio
import unittest
from unittest.mock import MagicMock, patch

from MathGame1 import (CONNECTIONS, DISCONNECT_TASKS, DOORS, HEART, HEX_COLUMN_LENGTHS,
                       HEX_DOORS, HEX_POSITIONS, KEY, POSITIONS, ROOMS, SKULL, TOKENS, Game,
                       analyze_board, connect_player, create_game, disconnect_player, draw_board,
                       draw_roll, expire_games, game_page, index, neighbors, score, score_overlay,
                       skull_overlay)


class IndexTests(unittest.TestCase):
    def test_waiting_games_update_without_recreating_inputs(self):
        buttons = []
        labels = {}
        inputs = {}

        def make_button(*args, **kwargs):
            button = MagicMock()
            buttons.append(button)
            return button

        def make_label(text):
            label = MagicMock()
            label.classes.return_value = label
            label.set_visibility.return_value = label
            labels[text] = label
            return label

        def make_input(text, **kwargs):
            element = MagicMock()
            element.classes.return_value = element
            element.props.return_value = element
            element.set_visibility.return_value = element
            inputs[text] = element
            return element

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(ROOMS, {}, clear=True), patch.dict(TOKENS, {}, clear=True), \
                patch('MathGame1.ui') as ui:
            ui.button.side_effect = make_button
            ui.label.side_effect = make_label
            ui.input.side_effect = make_input
            ui.refreshable.side_effect = refreshable
            index()
            update = ui.timer.call_args.args[1]
            self.assertIn('Math Game 1', ui.html.call_args.args[0])

            self.assertEqual([call.args[0] for call in ui.button.call_args_list],
                             ['Crear partida'])
            buttons[0].props.assert_not_called()
            inputs['Tu nombre'].set_visibility.assert_not_called()
            for label in labels.values():
                label.set_visibility.assert_called_once_with(False)
            inputs['Tu nombre'].value = 'Ana'

            ROOMS['NEW123'] = Game('NEW123')
            update()
            ui.label.assert_any_call('Partidas disponibles')
            self.assertEqual([call.args[0] for call in ui.button.call_args_list[-2:]],
                             ['Unirse a NEW123', 'Crear partida'])
            self.assertEqual(inputs['Tu nombre'].value, 'Ana')
            join = ui.button.call_args_list[-2].kwargs['on_click']
            join(None)
            token = ui.navigate.to.call_args.args[0].split('=')[1]
            self.assertIs(TOKENS[token], ROOMS['NEW123'])
            ROOMS.clear()
            update()

            ROOMS['PLAYIN'] = Game('PLAYIN', state='playing')
            update()
            self.assertEqual(ui.button.call_args.args[0], 'Crear partida')
            ui.label.assert_any_call('No hay partidas disponibles para unirse.')
            self.assertEqual(inputs['Tu nombre'].value, 'Ana')

            ROOMS.update({'Z12345': Game('Z12345'), 'A12345': Game('A12345'),
                          'FINISH': Game('FINISH', state='finished')})
            update()
            self.assertEqual([call.args[0] for call in ui.button.call_args_list[-3:]],
                             ['Unirse a A12345', 'Unirse a Z12345', 'Crear partida'])
            buttons[-3].props.assert_not_called()
            buttons[-1].props.assert_called_once_with('outline')
            for room_code in ('A12345', 'Z12345'):
                button = next(call for call in ui.button.call_args_list
                              if call.args[0] == f'Unirse a {room_code}')
                button.kwargs['on_click'](None)
                token = ui.navigate.to.call_args.args[0].split('=')[1]
                self.assertIs(TOKENS[token], ROOMS[room_code])

            update()
            self.assertEqual(ui.button.call_count, 8)
            ROOMS['A12345'].state = 'playing'
            update()
            self.assertEqual([call.args[0] for call in ui.button.call_args_list[-2:]],
                             ['Unirse a Z12345', 'Crear partida'])
            ROOMS['Z12345'].state = 'playing'
            update()
            self.assertEqual(ui.button.call_args.args[0], 'Crear partida')
            ROOMS.clear()
            update()
            self.assertEqual(ui.button.call_count, 12)
            self.assertEqual(ui.button.call_args.args[0], 'Crear partida')
            self.assertEqual(ui.input.call_count, 1)

    def test_creation_dialog_validates_and_applies_optional_time(self):
        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(ROOMS, {}, clear=True), patch.dict(TOKENS, {}, clear=True), \
                patch('MathGame1.ui') as ui:
            ui.refreshable.side_effect = refreshable
            ui.input.return_value.classes.return_value.value = 'Ana'
            ui.select.return_value.classes.return_value.value = 'square'
            checkbox, continue_checkbox = MagicMock(value=False), MagicMock(value=False)
            seconds, continue_seconds = MagicMock(value=30), MagicMock(value=15)
            ui.checkbox.side_effect = [checkbox, continue_checkbox]
            ui.number.side_effect = [MagicMock(bind_visibility_from=MagicMock(return_value=seconds)),
                                     MagicMock(bind_visibility_from=MagicMock(return_value=continue_seconds))]
            index()
            ui.button.call_args.kwargs['on_click']()
            continue_checkbox.bind_enabled_from.assert_called_once_with(checkbox, 'value')
            reset_continue = checkbox.on_value_change.call_args.args[0]
            continue_checkbox.value = True
            reset_continue(MagicMock(value=False))
            self.assertFalse(continue_checkbox.value)
            self.assertEqual(ROOMS, {})
            confirm = next(call.kwargs['on_click'] for call in ui.button.call_args_list
                           if call.args[0] == 'Crear')
            checkbox.value = True
            seconds.value = 0
            confirm()
            self.assertEqual(ROOMS, {})
            ui.notify.assert_called_once()
            seconds.value = 12
            continue_checkbox.value = True
            continue_seconds.value = 0
            confirm()
            self.assertEqual(ROOMS, {})
            continue_seconds.value = 7
            ui.select.return_value.classes.return_value.value = 'hex'
            confirm()
            game = next(iter(ROOMS.values()))
            self.assertEqual(game.turn_seconds, 12)
            self.assertEqual(game.continue_seconds, 7)
            self.assertEqual(game.board_mode, 'hex')


class DiceTests(unittest.TestCase):
    def test_numeric_faces_show_correct_pips_and_accessible_values(self):
        elements = []

        def element(tag):
            item = MagicMock()
            item.classes.return_value = item
            item.props.return_value = item
            elements.append(item)
            return item

        with patch('MathGame1.ui') as ui:
            ui.element.side_effect = element
            draw_roll((1, 2, 5))

        faces = [item for item in elements if item.classes.call_args.args[0] == 'die-face']
        self.assertEqual([item.props.call_args.args[0] for item in faces], [
            'role=img aria-label="Dado 1: 1"',
            'role=img aria-label="Dado 2: 2"',
            'role=img aria-label="Dado 3: 5"',
        ])
        pips = [item.style.call_args.args[0] for item in elements
                if item.classes.call_args.args[0] == 'die-pip']
        self.assertEqual(pips, [
            'grid-area: 2 / 2',
            'grid-area: 1 / 1', 'grid-area: 3 / 3',
            'grid-area: 1 / 1', 'grid-area: 1 / 3', 'grid-area: 2 / 2',
            'grid-area: 3 / 1', 'grid-area: 3 / 3',
        ])

    def test_special_faces_show_the_right_symbols(self):
        with patch('MathGame1.ui') as ui:
            draw_roll((6, 6, 6))
            self.assertEqual([call.args[0] for call in ui.label.call_args_list], [KEY, HEART, SKULL])
            props = [call.args[0] for call in ui.element.return_value.classes.return_value.props.call_args_list]
            self.assertEqual(props, ['role=img aria-label="Dado 1: llave, no se aplica"',
                                     'role=img aria-label="Dado 2: corazón, no se aplica"',
                                     'role=img aria-label="Dado 3: calavera"'])
            classes = [call.args[0] for call in ui.element.return_value.classes.call_args_list]
            self.assertEqual(classes, ['die-face ignored', 'die-face ignored', 'die-face'])

    def test_numeric_dice_are_crossed_only_when_skull_is_rolled(self):
        for roll, expected in [((2, 3, 6), ['die-face ignored', 'die-face ignored', 'die-face']),
                               ((2, 6, 4), ['die-face', 'die-face', 'die-face'])]:
            with self.subTest(roll=roll), patch('MathGame1.ui') as ui:
                draw_roll(roll)
                classes = [call.args[0] for call in ui.element.return_value.classes.call_args_list
                           if call.args[0].startswith('die-face')]
                self.assertEqual(classes, expected)


class TimedGameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game('TEST', turn_seconds=10)
        self.first = self.game.add_player('Ana')
        self.second = self.game.add_player('Luis')

    def test_creation_defaults_to_unlimited_and_rejects_invalid_limits(self):
        with patch.dict(ROOMS, {}, clear=True), patch.dict(TOKENS, {}, clear=True):
                game, _ = create_game('Ana')
                self.assertIsNone(game.turn_seconds)
                for value in (0, -1, 1.5, True, '10'):
                    with self.subTest(value=value), self.assertRaises(ValueError):
                        create_game('Luis', value)
                with self.assertRaisesRegex(ValueError, 'requiere un límite de tiempo por turno'):
                    create_game('Luis', continue_seconds=15)
                game, _ = create_game('Luis', 10)
                self.assertEqual(game.turn_seconds, 10)

    def test_hexagonal_game_creation_uses_hexagonal_positions(self):
        with patch.dict(ROOMS, {}, clear=True), patch.dict(TOKENS, {}, clear=True):
            game, player = create_game('Ana', board_mode='hex')
        self.assertEqual(game.board_mode, 'hex')
        self.assertEqual(set(player.board), set(HEX_POSITIONS))
        with patch.dict(ROOMS, {}, clear=True), patch.dict(TOKENS, {}, clear=True):
            with self.assertRaisesRegex(ValueError, 'tipo de tablero'):
                create_game('Luis', board_mode='triangle')

    def test_deadline_is_exact_and_restart_waits_for_both_players(self):
        with patch('MathGame1.time.monotonic', return_value=100), \
                    patch('MathGame1.RNG.choice', side_effect=lambda values: (
                        (2, 3, 4) if (2, 3, 4) in values else values[0])):
                self.game.start(self.first.token)
                self.assertEqual(self.game.deadline, 110)
                self.assertEqual(self.game.remaining_seconds(), 10)
                self.game.place(self.first.token, POSITIONS[0], 2, self.game.turn)
        with patch('MathGame1.time.monotonic', return_value=109.9):
                self.game.expire_turn()
                self.assertEqual(self.game.remaining_seconds(), 1)
                self.assertEqual(self.game.submitted, {self.first.token})
        with patch('MathGame1.time.monotonic', return_value=110), \
                    patch('MathGame1.RNG.choice', side_effect=lambda values: values[0]):
                self.game.expire_turn()
                self.game.expire_turn()
                self.assertEqual(self.game.timed_out, {self.second.token})
                self.assertEqual(sum(v is not None for v in self.first.board.values()), 1)
                self.assertEqual(sum(v is not None for v in self.second.board.values()), 1)
                self.assertIsNone(self.game.deadline)
                self.assertEqual(self.game.state, 'between_turns')
                self.game.continue_turn(self.first.token, self.game.turn)
                self.assertIsNone(self.game.deadline)
        with patch('MathGame1.time.monotonic', return_value=200), \
                    patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
                self.game.continue_turn(self.second.token, self.game.turn)
        self.assertEqual(self.game.deadline, 210)
        self.assertEqual(self.game.timed_out, set())

    def test_automatic_moves_respect_roll_and_skull_targets(self):
        for roll in ((2, 3, 4), (6, 2, 3), (2, 6, 4), (6, 6, 4), (2, 3, 6)):
                with self.subTest(roll=roll):
                    game = Game('TEST', turn_seconds=5)
                    ana, luis = game.add_player('Ana'), game.add_player('Luis')
                    with patch('MathGame1.time.monotonic', return_value=10), \
                            patch('MathGame1.RNG.choice', return_value=roll):
                        game.start(ana.token)
                    expected_choices = game.choices()
                    with patch('MathGame1.time.monotonic', return_value=15), \
                            patch('MathGame1.RNG.choice', side_effect=lambda values: values[-1]):
                        game.expire_turn()
                    self.assertEqual(game.timed_out, {ana.token, luis.token})
                    for p in (ana, luis):
                        board = game.player(game.targets[p.token]).board if roll[2] == 6 else p.board
                        filled = [(pos, value) for pos, value in board.items() if value is not None]
                        self.assertEqual(len(filled), 1)
                        pos, value = filled[0]
                        self.assertEqual(pos in DOORS, roll[0] == 6 and roll[2] != 6)
                        if roll[2] == 6:
                            self.assertEqual(value, SKULL)
                        elif roll == (6, 6, 4):
                            self.assertEqual(value, 15)
                        else:
                            self.assertIn(value, expected_choices)

    def test_automatic_move_skips_passed_players_and_works_without_clients(self):
        for pos in DOORS:
                self.first.board[pos] = 1
        with patch('MathGame1.time.monotonic', return_value=10), \
                    patch('MathGame1.RNG.choice', return_value=(6, 2, 3)):
                self.game.start(self.first.token)
        self.assertEqual(self.game.submitted, {self.first.token})
        with patch.dict(ROOMS, {'TEST': self.game}, clear=True), \
                    patch('MathGame1.time.monotonic', return_value=20), \
                    patch('MathGame1.RNG.choice', side_effect=lambda values: values[0]):
                expire_games()
        self.assertEqual(self.game.timed_out, {self.second.token})
        self.assertEqual(self.game.state, 'between_turns')

    def test_unlimited_game_does_not_expire_and_late_placement_is_rejected(self):
        self.game.turn_seconds = None
        with patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
                self.game.start(self.first.token)
        self.game.expire_turn()
        self.assertIsNone(self.game.remaining_seconds())
        self.assertEqual(self.game.submitted, set())
        self.game.deadline = 10
        with patch('MathGame1.time.monotonic', return_value=10), \
                    patch('MathGame1.RNG.choice', side_effect=lambda values: values[0]):
                with self.assertRaises(ValueError):
                    self.game.place(self.first.token, POSITIONS[-1], 2, self.game.turn)
        self.assertEqual(sum(v is not None for v in self.first.board.values()), 1)
        self.assertIsNone(self.first.board[POSITIONS[-1]])


class ContinueTimeoutTests(unittest.TestCase):
    def setUp(self):
        self.game = Game('TEST', turn_seconds=20, continue_seconds=5)
        self.ana, self.luis = self.game.add_player('Ana'), self.game.add_player('Luis')
        with patch('MathGame1.time.monotonic', return_value=100), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            self.game.start(self.ana.token)
            self.game.place(self.ana.token, POSITIONS[0], 2, self.game.turn)
            self.game.place(self.luis.token, POSITIONS[0], 2, self.game.turn)

    def test_limit_starts_when_turn_ends_and_expires_without_clients(self):
        self.assertEqual(self.game.continue_deadline, 105)
        with patch('MathGame1.time.monotonic', return_value=104.9):
            self.game.continue_turn(self.ana.token, 1)
            self.game.expire_continue()
            self.assertEqual(self.game.continue_remaining_seconds(), 1)
            self.assertEqual(self.game.state, 'between_turns')
        with patch.dict(ROOMS, {'TEST': self.game}, clear=True), \
                patch('MathGame1.time.monotonic', return_value=105), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            expire_games()
            expire_games()
        self.assertEqual(self.game.turn, 2)
        self.assertEqual(self.game.state, 'playing')
        self.assertEqual(self.game.deadline, 125)
        self.assertIsNone(self.game.continue_deadline)
        self.assertEqual(self.game.ready, set())

    def test_late_click_advances_once_and_is_rejected(self):
        with patch('MathGame1.time.monotonic', return_value=105), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            with self.assertRaises(ValueError):
                self.game.continue_turn(self.ana.token, 1)
        self.assertEqual(self.game.turn, 2)
        self.assertEqual(self.game.state, 'playing')

    def test_all_confirmations_advance_early(self):
        with patch('MathGame1.time.monotonic', return_value=102), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            self.game.continue_turn(self.ana.token, 1)
            self.game.continue_turn(self.luis.token, 1)
        self.assertEqual(self.game.turn, 2)
        self.assertIsNone(self.game.continue_deadline)

    def test_no_limit_waits_and_invalid_settings_are_rejected(self):
        self.game.continue_deadline = None
        self.game.continue_seconds = None
        with patch('MathGame1.time.monotonic', return_value=10000):
            self.game.expire_continue()
        self.assertEqual(self.game.state, 'between_turns')
        for value in (0, -1, 1.5, True, '10'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                create_game('Ana', continue_seconds=value)

    def test_expiry_after_final_move_displays_results(self):
        for p in self.game.players:
            for pos in POSITIONS:
                if pos not in DOORS:
                    p.board[pos] = 1
        with patch('MathGame1.time.monotonic', return_value=105):
            self.game.expire_continue()
        self.assertEqual(self.game.state, 'finished')
        self.assertIsNone(self.game.continue_deadline)

    def test_departure_that_completes_turn_starts_continue_limit(self):
        game = Game('TEST', turn_seconds=10, continue_seconds=5)
        players = [game.add_player(name) for name in ('Ana', 'Luis', 'María')]
        with patch('MathGame1.time.monotonic', return_value=100), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            game.start(players[0].token)
            for p in players[:2]:
                game.place(p.token, POSITIONS[0], 2, game.turn)
            game.remove_player(players[2].token)
        self.assertEqual(game.state, 'between_turns')
        self.assertEqual(game.continue_deadline, 105)

    def test_expired_playing_turn_starts_separate_continue_limit(self):
        game = Game('TEST', turn_seconds=10, continue_seconds=5)
        ana, luis = game.add_player('Ana'), game.add_player('Luis')
        with patch('MathGame1.time.monotonic', return_value=100), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            game.start(ana.token)
        with patch.dict(ROOMS, {'TEST': game}, clear=True), \
                patch('MathGame1.time.monotonic', return_value=110), \
                patch('MathGame1.RNG.choice', side_effect=lambda values: values[0]):
            expire_games()
        self.assertEqual(game.timed_out, {ana.token, luis.token})
        self.assertEqual(game.continue_deadline, 115)
        self.assertEqual(game.state, 'between_turns')


class DisconnectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_connection_status_changes_increment_the_game_revision(self):
        game = Game('TEST')
        player = game.add_player('Ana')
        with patch.dict(TOKENS, {player.token: game}, clear=True), \
                patch.dict(CONNECTIONS, {}, clear=True), patch.dict(DISCONNECT_TASKS, {}, clear=True):
            revision = game.revision
            connect_player(game, player.token, 'first')
            self.assertEqual(game.revision, revision + 1)
            connect_player(game, player.token, 'second')
            self.assertEqual(game.revision, revision + 1)
            disconnect_player(game, player.token, 'first')
            self.assertEqual(game.revision, revision + 1)
            disconnect_player(game, player.token, 'second')
            self.assertEqual(game.revision, revision + 2)
            DISCONNECT_TASKS[player.token].cancel()

    async def test_disconnect_waits_and_reconnection_or_other_tab_prevents_removal(self):
        game = Game('TEST')
        ana = game.add_player('Ana')
        game.add_player('Luis')
        with patch.dict(TOKENS, {p.token: game for p in game.players}, clear=True), \
                patch.dict(CONNECTIONS, {}, clear=True), patch.dict(DISCONNECT_TASKS, {}, clear=True), \
                patch('MathGame1.DISCONNECT_GRACE_SECONDS', 0.02):
            connect_player(game, ana.token, 'first')
            connect_player(game, ana.token, 'second')
            disconnect_player(game, ana.token, 'first')
            self.assertNotIn(ana.token, DISCONNECT_TASKS)
            disconnect_player(game, ana.token, 'second')
            await asyncio.sleep(0.005)
            connect_player(game, ana.token, 'third')
            await asyncio.sleep(0.03)
            self.assertIn(ana, game.players)
            disconnect_player(game, ana.token, 'third')
            await asyncio.sleep(0.03)
            self.assertNotIn(ana, game.players)
            self.assertNotIn(ana.token, TOKENS)

    def test_waiting_host_transfers_and_empty_room_is_removed(self):
        game = Game('TEST')
        ana, luis = game.add_player('Ana'), game.add_player('Luis')
        with patch.dict(ROOMS, {'TEST': game}, clear=True), \
                patch.dict(TOKENS, {ana.token: game, luis.token: game}, clear=True):
            game.remove_player(ana.token)
            self.assertIs(game.players[0], luis)
            self.assertNotIn(ana.token, TOKENS)
            game.remove_player(luis.token)
            self.assertNotIn('TEST', ROOMS)

    def test_departure_unblocks_playing_and_between_turns(self):
        for state in ('playing', 'between_turns'):
            with self.subTest(state=state):
                game = Game('TEST', turn_seconds=10)
                ana, luis, maria = [game.add_player(name) for name in ('Ana', 'Luis', 'María')]
                with patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
                    game.start(ana.token)
                if state == 'playing':
                    game.place(ana.token, POSITIONS[0], 2, game.turn)
                    game.place(luis.token, POSITIONS[0], 2, game.turn)
                    game.remove_player(maria.token)
                    self.assertEqual(game.state, 'between_turns')
                else:
                    for p in game.players:
                        game.place(p.token, POSITIONS[0], 2, game.turn)
                    game.continue_turn(ana.token, game.turn)
                    game.continue_turn(luis.token, game.turn)
                    with patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
                        game.remove_player(maria.token)
                    self.assertEqual(game.state, 'playing')
                    self.assertEqual(game.turn, 2)

    def test_last_remaining_player_finishes_and_is_ranked(self):
        game = Game('TEST', turn_seconds=10)
        ana, luis = game.add_player('Ana'), game.add_player('Luis')
        with patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            game.start(ana.token)
        game.remove_player(luis.token)
        self.assertEqual(game.players, [ana])
        self.assertEqual(game.state, 'finished')
        self.assertTrue(game.ended_early)
        self.assertIsNone(game.deadline)

    def test_skull_target_is_reassigned_and_full_target_passes(self):
        game = Game('TEST', turn_seconds=10)
        ana, luis, maria = [game.add_player(name) for name in ('Ana', 'Luis', 'María')]
        for pos in POSITIONS:
            if pos not in DOORS:
                maria.board[pos] = 1
        with patch('MathGame1.RNG.choice', return_value=(2, 3, 6)), \
                patch('MathGame1.RNG.shuffle'):
            game.start(ana.token)
        self.assertEqual(game.targets[ana.token], luis.token)
        game.remove_player(luis.token)
        self.assertEqual(game.targets[ana.token], maria.token)
        self.assertEqual(game.targets[maria.token], ana.token)
        self.assertIn(ana.token, game.submitted)
        self.assertNotIn(maria.token, game.submitted)
        game.place(maria.token, POSITIONS[0], None, game.turn)
        self.assertEqual(ana.board[POSITIONS[0]], SKULL)
        self.assertEqual(game.state, 'between_turns')


class GameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game('TEST', turn_seconds=20)
        self.first = self.game.add_player('Ana')
        self.second = self.game.add_player('Luis')

    def test_board_shape_and_doors(self):
        self.assertEqual([sum(row == r for row, _ in POSITIONS) for r in range(6)],
                         [2, 4, 6, 6, 6, 6])
        self.assertEqual(DOORS, {(1, 3), (2, 2), (3, 3), (4, 0), (4, 5), (5, 2), (5, 3)})
        self.assertEqual(len(self.first.board), 30)

    def test_hex_board_shape_and_doors(self):
        self.assertEqual([sum(column == c for _, column in HEX_POSITIONS) for c in range(7)],
                         list(HEX_COLUMN_LENGTHS))
        self.assertEqual(HEX_DOORS, {
            (2, 0), (4, 0), (5, 2), (1, 3), (3, 3), (5, 4), (2, 6), (4, 6),
        })
        game = Game('HEX', board_mode='hex')
        player = game.add_player('Ana')
        self.assertEqual(set(player.board), set(HEX_POSITIONS))
        self.assertTrue(all(len(neighbors(position, 'hex')) <= 6 for position in HEX_POSITIONS))

    def test_hex_board_draws_an_outline_for_every_cell(self):
        rendered_buttons = []

        def make_button(*args, **kwargs):
            button = MagicMock()
            button.classes.return_value = button
            button.style.return_value = button
            button.props.return_value = button
            rendered_buttons.append(button)
            return button

        board = dict.fromkeys(HEX_POSITIONS)
        skull_position = next(position for position in HEX_POSITIONS if position not in HEX_DOORS)
        number_position = next(
            position for position in HEX_POSITIONS
            if position not in HEX_DOORS and position != skull_position
        )
        board[skull_position] = SKULL
        board[number_position] = 9
        with patch('MathGame1.ui') as ui:
            ui.button.side_effect = make_button
            draw_board(board, None, skull_target=True, board_mode='hex')
        self.assertEqual(ui.button.call_count, len(HEX_POSITIONS))
        self.assertEqual(ui.html.call_count, 1)
        self.assertEqual(ui.html.call_args.args[0].count('<polygon '), len(HEX_POSITIONS))
        self.assertIn('stroke="white"', ui.html.call_args.args[0])
        large_symbol_style = 'font-size: calc(100cqw / 6 * 0.8); line-height: 1'
        for position in (next(iter(HEX_DOORS)), skull_position):
            button = rendered_buttons[HEX_POSITIONS.index(position)]
            self.assertEqual(button.style.call_args_list[-1].args[0], large_symbol_style)
        number_button = rendered_buttons[HEX_POSITIONS.index(number_position)]
        self.assertEqual(number_button.props.call_args_list[-1].args[0], 'color=dark')

    def test_choices_and_special_dice(self):
        self.game.roll = (2, 3, 4)
        self.assertEqual(self.game.choices(), [2, 3, 4, 5, 6, 7, 9])
        for die in range(1, 6):
            self.game.roll = (6, 6, die)
            self.assertEqual(self.game.choices(), list(range(1, 16)))
        self.game.roll = (2, 6, 4)
        self.assertEqual(self.game.choices(), list(range(1, 16)))
        self.game.roll = (6, 6, 6)
        self.assertEqual(self.game.choices(), [])

    def test_key_and_heart_require_a_door_and_allow_any_number(self):
        self.game.state = 'playing'
        self.game.roll = (6, 6, 4)
        self.game.turn = 1
        door = next(iter(DOORS))
        normal = next(pos for pos in POSITIONS if pos not in DOORS)
        for number in (0, 16):
            with self.subTest(number=number), self.assertRaises(ValueError):
                self.game.place(self.first.token, door, number, self.game.turn)
        with self.assertRaises(ValueError):
            self.game.place(self.first.token, normal, 15, self.game.turn)
        self.game.place(self.first.token, door, 15, self.game.turn)
        self.game.place(self.second.token, door, 1, self.game.turn)
        self.assertEqual(self.first.board[door], 15)
        self.assertEqual(self.second.board[door], 1)

    def test_incorrect_number_uses_valid_random_number_and_empty_matching_cell(self):
        for roll, door in [((2, 3, 4), False), ((6, 2, 3), True)]:
            with self.subTest(roll=roll):
                self.game.state = 'playing'
                self.game.roll = roll
                self.game.turn += 1
                self.game.submitted.clear()
                positions = [pos for pos in POSITIONS if (pos in DOORS) == door]
                self.first.board[positions[0]] = 10
                with patch('MathGame1.RNG.choice', side_effect=lambda values: values[-1]) as choose:
                    position, number = self.game.place_random(self.first.token, self.game.turn)
                self.assertEqual(choose.call_args_list[0].args[0], self.game.choices())
                self.assertNotIn(positions[0], choose.call_args_list[1].args[0])
                self.assertTrue(all((pos in DOORS) == door for pos in choose.call_args_list[1].args[0]))
                self.assertEqual(self.first.board[position], number)
                self.assertIn(self.first.token, self.game.submitted)

    def test_random_placement_rejects_stale_submitted_and_skull_turns(self):
        self.game.state = 'playing'
        self.game.roll = (2, 3, 4)
        self.game.turn = 2
        with patch('MathGame1.RNG.choice') as choose:
            with self.assertRaises(ValueError):
                self.game.place_random(self.first.token, 1)
            self.game.submitted.add(self.first.token)
            with self.assertRaises(ValueError):
                self.game.place_random(self.first.token, 2)
            self.game.submitted.clear()
            self.game.roll = (2, 3, 6)
            with self.assertRaises(ValueError):
                self.game.place_random(self.first.token, 2)
            choose.assert_not_called()

    def test_placement_validation_and_turn_barrier(self):
        with patch('MathGame1.RNG.choice', return_value=(6, 2, 3)):
            self.game.start(self.first.token)
        turn = self.game.turn
        door = next(iter(DOORS))
        normal = next(pos for pos in POSITIONS if pos not in DOORS)
        with self.assertRaises(ValueError):
            self.game.place(self.first.token, normal, 2, turn)
        with self.assertRaises(ValueError):
            self.game.place(self.first.token, door, 6, turn)
        self.game.place(self.first.token, door, 5, turn)
        with self.assertRaises(ValueError):
            self.game.place(self.first.token, door, 5, turn)
        self.assertEqual(self.game.turn, turn)
        self.game.place(self.second.token, door, 2, turn)
        self.assertEqual(self.game.state, 'between_turns')
        self.assertEqual(self.game.turn, turn)
        self.game.continue_turn(self.first.token, turn)
        self.assertEqual(self.game.state, 'between_turns')
        with self.assertRaises(ValueError):
            self.game.continue_turn(self.first.token, turn)
        with self.assertRaises(ValueError):
            self.game.continue_turn('invalid-token', turn)
        with self.assertRaises(ValueError):
            self.game.continue_turn(self.second.token, turn + 1)
        with patch('MathGame1.RNG.choice', return_value=(1, 2, 3)):
            self.game.continue_turn(self.second.token, turn)
        self.assertEqual(self.game.turn, turn + 1)
        self.assertEqual(self.game.state, 'playing')
        self.assertEqual(self.game.ready, set())
        with self.assertRaises(ValueError):
            self.game.place(self.first.token, normal, 1, turn)

    def test_unlimited_game_advances_immediately_after_everyone_plays(self):
        game = Game('TEST')
        first, second = game.add_player('Ana'), game.add_player('Luis')
        with patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            game.start(first.token)
            game.place(first.token, POSITIONS[0], 2, game.turn)
            game.place(second.token, POSITIONS[0], 2, game.turn)
        self.assertEqual(game.state, 'playing')
        self.assertEqual(game.turn, 2)
        self.assertEqual(game.ready, set())

    def test_skulls_are_anonymous_other_boards_and_override_dice(self):
        with patch('MathGame1.RNG.choice', return_value=(6, 6, 6)):
            self.game.start(self.first.token)
        self.assertEqual(self.game.targets[self.first.token], self.second.token)
        pos = next(pos for pos in POSITIONS if pos not in DOORS)
        self.game.place(self.first.token, pos, None, self.game.turn)
        self.assertEqual(self.second.board[pos], SKULL)
        self.assertIsNone(self.first.board[pos])

    def test_rerolls_and_skull_passes(self):
        self.game.state = 'playing'
        for player in self.game.players:
            for pos in DOORS:
                player.board[pos] = 1
        with patch('MathGame1.RNG.choice', side_effect=lambda rolls: self.assertTrue(
                all(roll[0] != 6 or roll[2] == 6 for roll in rolls)) or (1, 1, 1)):
            self.game.next_turn()
        for pos in POSITIONS:
            if pos not in DOORS:
                self.second.board[pos] = 1
        with patch('MathGame1.RNG.choice', return_value=(1, 1, 6)):
            self.game.next_turn()
        self.assertIn(self.first.token, self.game.submitted)
        self.assertNotIn(self.second.token, self.game.submitted)

    def test_complete_game(self):
        hex_game = Game('HEX', turn_seconds=20, board_mode='hex')
        hex_game.add_player('María')
        hex_game.add_player('Luis')
        for game in (self.game, hex_game):
            with self.subTest(board_mode=game.board_mode), \
                    patch('MathGame1.RNG.choice', return_value=(1, 1, 1)):
                game.start(game.players[0].token)
                while game.state != 'finished':
                    turn = game.turn
                    if game.state == 'between_turns':
                        for player in game.players:
                            game.continue_turn(player.token, turn)
                        continue
                    for player in game.players:
                        if player.token in game.submitted:
                            continue
                        roll = game.roll
                        skull = roll[2] == 6
                        target = game.player(game.targets[player.token]) if skull else player
                        door = not skull and roll[0] == 6
                        position = next(
                            pos for pos in game.positions
                            if (pos in game.doors) == door and target.board[pos] is None
                        )
                        game.place(player.token, position, None if skull else game.choices()[0], turn)
                self.assertTrue(all(all(player.board[pos] is not None
                                        for pos in game.positions if pos not in game.doors)
                                    for player in game.players))

    def test_game_finishes_with_empty_doors(self):
        self.game.state = 'playing'
        for player in self.game.players:
            for pos in POSITIONS:
                if pos not in DOORS:
                    player.board[pos] = 1
        self.game.next_turn()
        self.assertEqual(self.game.state, 'finished')
        self.assertIsNone(self.game.roll)

    def test_players_without_matching_cells_pass(self):
        self.game.state = 'playing'
        for pos in POSITIONS:
            if pos not in DOORS:
                self.first.board[pos] = 1
            else:
                self.second.board[pos] = 1
        with patch('MathGame1.RNG.choice', side_effect=lambda rolls: (
                self.assertIn((1, 1, 1), rolls) or (1, 1, 1))):
            self.game.next_turn()
        self.assertIn(self.first.token, self.game.submitted)
        self.assertNotIn(self.second.token, self.game.submitted)
        with patch('MathGame1.RNG.choice', return_value=(6, 1, 1)):
            self.game.next_turn()
        self.assertNotIn(self.first.token, self.game.submitted)
        self.assertIn(self.second.token, self.game.submitted)

    def test_last_normal_placement_finishes_game(self):
        self.game.state = 'playing'
        normal_positions = [pos for pos in POSITIONS if pos not in DOORS]
        for player in self.game.players:
            for pos in normal_positions:
                player.board[pos] = 1
        last = normal_positions[-1]
        self.second.board[last] = None
        with patch('MathGame1.RNG.choice', return_value=(1, 1, 1)):
            self.game.next_turn()
        self.assertIn(self.first.token, self.game.submitted)
        self.game.place(self.second.token, last, 1, self.game.turn)
        self.assertEqual(self.game.state, 'between_turns')
        self.game.continue_turn(self.first.token, self.game.turn)
        self.assertEqual(self.game.state, 'between_turns')
        self.game.continue_turn(self.second.token, self.game.turn)
        self.assertEqual(self.game.state, 'finished')
        self.assertTrue(any(value is None for value in self.second.board.values()))

    def test_scoring(self):
        board = dict.fromkeys(POSITIONS)
        board.update({(0, 2): 1, (0, 3): 2, (1, 4): 3,
                      (3, 0): 7, (3, 1): 7, (4, 0): 7,
                      (3, 4): 7, (3, 5): 7, (4, 5): 7,
                      (5, 0): SKULL, (5, 1): 9, (5, 5): SKULL})
        self.assertEqual(score(board), {'secuencias': 3, 'grupos': 3, 'calaveras': 0, 'total': 6})

    def test_hex_scoring_uses_only_hexagonal_neighbors(self):
        board = dict.fromkeys(HEX_POSITIONS)
        board.update({(2, 0): 1, (3, 1): 2, (1, 1): 7, (1, 2): 7,
                      (2, 2): 7, (2, 4): SKULL, (3, 5): 9})
        analysis = analyze_board(board, 'hex')
        self.assertEqual(analysis.scores['secuencias'], 0)
        self.assertEqual(analysis.scores['grupos'], 3)
        self.assertEqual(analysis.negative_skulls, {(2, 4)})
        self.assertEqual(analyze_board(board).scores['secuencias'], 2)
        self.assertEqual(score(board, 'hex'), analysis.scores)

    def test_only_longest_increasing_sequence_scores(self):
        board = dict.fromkeys(POSITIONS)
        board.update({(0, 2): 1, (0, 3): 2, (1, 4): 3, (2, 5): 4,
                      (4, 0): 10, (5, 0): 11, (5, 5): 8})
        analysis = analyze_board(board)
        self.assertEqual(analysis.scores['secuencias'], 4)
        self.assertEqual([board[pos] for pos in analysis.longest_sequence], [1, 2, 3, 4])
        self.assertIn(((4, 0), (5, 0)), analysis.sequence_edges)

    def test_scoring_annotations_match_groups_and_skulls(self):
        board = dict.fromkeys(POSITIONS)
        board.update({(2, 0): 7, (2, 1): 7, (3, 0): 7,
                      (4, 4): 8, (4, 5): 8, (5, 5): 8,
                      (0, 2): SKULL, (1, 1): 9, (5, 0): SKULL})
        analysis = analyze_board(board)
        self.assertEqual(analysis.scores['grupos'], 6)
        self.assertEqual(analysis.group_cells, {(2, 0), (2, 1), (3, 0), (4, 4), (4, 5), (5, 5)})
        self.assertEqual(analysis.positive_skulls, {(0, 2)})
        self.assertEqual(analysis.negative_skulls, {(5, 0)})
        overlay = skull_overlay(analysis)
        self.assertIn('stroke="#dc2626"', overlay)
        self.assertEqual(overlay.count('<path '), 1)
        self.assertNotIn('stroke="#dc2626"', score_overlay(analysis))

    def test_scoring_lines_and_skull_crosses_use_separate_layers(self):
        board = dict.fromkeys(POSITIONS)
        board.update({(0, 2): SKULL, (2, 0): 1, (2, 1): 2})
        analysis = analyze_board(board)
        overlays = [MagicMock(), MagicMock()]
        with patch('MathGame1.ui') as ui:
            ui.html.side_effect = overlays
            draw_board(board, None, analysis=analysis)
            self.assertIn('stroke="#15803d"', ui.html.call_args_list[0].args[0])
            self.assertNotIn('stroke="#dc2626"', ui.html.call_args_list[0].args[0])
            self.assertIn('stroke="#dc2626"', ui.html.call_args_list[1].args[0])
            self.assertNotIn('stroke="#15803d"', ui.html.call_args_list[1].args[0])
            self.assertIn('z-10', overlays[0].classes.call_args.args[0])
            self.assertIn('z-30', overlays[1].classes.call_args.args[0])

    def test_isolated_number_does_not_score_as_sequence(self):
        board = dict.fromkeys(POSITIONS)
        board[(0, 2)] = 1
        analysis = analyze_board(board)
        self.assertEqual(analysis.scores['secuencias'], 0)
        self.assertEqual(analysis.longest_sequence, [])

    def test_sequence_overlay_only_shows_shorter_complete_paths_of_at_least_three(self):
        board = dict.fromkeys(POSITIONS)
        board.update({(0, 2): 1, (0, 3): 2, (1, 4): 3, (2, 5): 4,
                      (3, 0): 7, (4, 0): 8, (5, 0): 9,
                      (4, 4): 12, (5, 5): 13})
        overlay = score_overlay(analyze_board(board))
        self.assertEqual(overlay.count('stroke="#15803d"'), 3)
        self.assertEqual(overlay.count('stroke="#64748b"'), 2)
        self.assertEqual(overlay.count('stroke-dasharray="12 8"'), 2)

    def test_tied_longest_paths_are_not_shown_as_shorter_sequences(self):
        board = dict.fromkeys(POSITIONS)
        board.update({(0, 2): 1, (0, 3): 2, (1, 4): 3,
                      (3, 0): 7, (4, 0): 8, (5, 0): 9})
        overlay = score_overlay(analyze_board(board))
        self.assertEqual(overlay.count('stroke="#15803d"'), 2)
        self.assertNotIn('stroke="#64748b"', overlay)

    def test_short_branch_of_long_sequence_is_shown(self):
        board = dict.fromkeys(POSITIONS)
        board.update({(0, 2): 1, (0, 3): 2, (1, 4): 3, (2, 5): 4, (1, 2): 3})
        analysis = analyze_board(board)
        self.assertIn(((0, 3), (1, 2)), analysis.shorter_sequence_edges)
        self.assertIn(((0, 2), (0, 3)), analysis.shorter_sequence_edges)
        overlay = score_overlay(analysis)
        self.assertEqual(overlay.count('stroke="#15803d"'), 3)
        self.assertEqual(overlay.count('stroke="#64748b"'), 1)


class GamePageTests(unittest.TestCase):
    def test_waiting_room_shows_player_count_presence_and_starts_only_online_players(self):
        game = Game('TEST')
        ana, luis, maria = [game.add_player(name) for name in ('Ana', 'Luis', 'María')]
        labels = []

        def make_label(text):
            labels.append(text)
            return MagicMock()

        with patch.dict(TOKENS, {p.token: game for p in game.players}, clear=True), \
                patch.dict(CONNECTIONS, {ana.token: {'ana'}, luis.token: {'luis'}}, clear=True), \
                patch('MathGame1.ui') as ui:
            ui.refreshable.side_effect = lambda render: render
            ui.label.side_effect = make_label
            game_page(ana.token)

            self.assertIn('3', labels)
            self.assertIn('2 en línea', labels)
            self.assertIn('En línea', labels)
            self.assertIn('Desconectado', labels)
            start = next(call.kwargs['on_click'] for call in ui.button.call_args_list
                         if call.args[0] == 'Empezar partida')
            start()
            self.assertNotIn(maria.token, TOKENS)

        self.assertEqual(game.state, 'playing')
        self.assertEqual(game.players, [ana, luis])

    def test_waiting_room_needs_two_online_players_before_removing_anyone(self):
        game = Game('TEST')
        ana, luis = game.add_player('Ana'), game.add_player('Luis')
        with patch.dict(CONNECTIONS, {ana.token: {'ana'}}, clear=True):
            with self.assertRaisesRegex(ValueError, 'dos jugadores en línea'):
                game.start(ana.token, {ana.token})
        self.assertEqual(game.players, [ana, luis])
        self.assertEqual(game.state, 'waiting')

    def test_instruction_precedes_dice_for_each_turn_type(self):
        for roll, instruction in (
                ((2, 3, 4), 'Número y casilla sin puerta; fallo: al azar.'),
                ((6, 3, 4), 'Número y puerta; fallo: jugada al azar.'),
                ((2, 3, 6), 'Calavera: casilla sin puerta en tablero anónimo.')):
            with self.subTest(roll=roll):
                game = Game('TEST')
                ana, luis = game.add_player('Ana'), game.add_player('Luis')
                with patch('MathGame1.RNG.choice', return_value=roll):
                    game.start(ana.token)
                events = []

                def label(text):
                    events.append(text)
                    return MagicMock()

                with patch.dict(TOKENS, {ana.token: game}, clear=True), \
                        patch('MathGame1.ui') as ui, patch('MathGame1.draw_board'), \
                        patch('MathGame1.draw_roll', side_effect=lambda _: events.append('dados')):
                    ui.refreshable.side_effect = lambda render: render
                    ui.label.side_effect = label
                    game_page(ana.token)
                self.assertLess(events.index(instruction), events.index('dados'))

    def test_nicegui_2_disconnect_handler_does_not_depend_on_stale_tab_id(self):
        game = Game('TEST')
        player = game.add_player('Ana')
        with patch.dict(TOKENS, {player.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.nicegui_version', '2.0.0'), \
                patch('MathGame1.disconnect_player') as disconnect:
            ui.refreshable.side_effect = lambda render: render
            ui.context.client.has_socket_connection = True
            game_page(player.token)
            ui.context.client.on_disconnect.call_args.args[0]()
            disconnect.assert_called_once_with(game, player.token, ui.context.client.id)

    def test_continue_countdown_updates_without_redrawing(self):
        game = Game('TEST', turn_seconds=10, continue_seconds=5)
        ana, luis = game.add_player('Ana'), game.add_player('Luis')
        with patch('MathGame1.time.monotonic', return_value=100), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            game.start(ana.token)
            game.place(ana.token, POSITIONS[0], 2, game.turn)
            game.place(luis.token, POSITIONS[0], 2, game.turn)

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        labels = {}

        def make_label(text):
            label = MagicMock()
            label.classes.return_value = label
            labels[text] = label
            return label

        with patch.dict(TOKENS, {ana.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board, \
                patch('MathGame1.time.monotonic', return_value=100):
            ui.refreshable.side_effect = refreshable
            ui.label.side_effect = make_label
            game_page(ana.token)
            label = labels['Continuación automática en 5 s']
            with patch('MathGame1.time.monotonic', return_value=103):
                ui.timer.call_args.args[1]()
            label.set_text.assert_called_once_with('Continuación automática en 2 s')
            board.assert_not_called()

    def test_clock_updates_without_redrawing_board_and_late_choice_expires(self):
        game = Game('TEST', turn_seconds=10)
        ana, luis = game.add_player('Ana'), game.add_player('Luis')
        with patch('MathGame1.time.monotonic', return_value=100), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            game.start(ana.token)

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(TOKENS, {ana.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board, \
                patch('MathGame1.time.monotonic', return_value=100):
            ui.refreshable.side_effect = refreshable
            labels = {}

            def make_label(text):
                label = MagicMock()
                label.classes.return_value = label
                labels[text] = label
                return label

            ui.label.side_effect = make_label
            game_page(ana.token)
            ui.label.assert_any_call('⏱ 10 s')
            self.assertNotIn('Tu tiempo', labels)
            clock = labels['⏱ 10 s']
            clock.set_text.reset_mock()
            clock.classes.reset_mock()
            update = ui.timer.call_args.args[1]
            choice = next(call.kwargs['on_click'] for call in ui.button.call_args_list
                          if call.args[0] == '2')
            update()
            clock.classes.assert_called_with(add=None, remove='clock-warning')
            with patch('MathGame1.time.monotonic', return_value=101):
                update()
            clock.set_text.assert_called_with('⏱ 9 s')
            clock.classes.assert_called_with(add='clock-warning', remove=None)
            with patch('MathGame1.time.monotonic', return_value=105):
                update()
            self.assertEqual(board.call_count, 1)
            clock.set_text.assert_called_with('⏱ 5 s')
            with patch('MathGame1.time.monotonic', return_value=110), \
                    patch('MathGame1.RNG.choice', side_effect=lambda values: values[0]):
                choice(None)
            self.assertEqual(game.timed_out, {ana.token, luis.token})
            self.assertEqual(game.state, 'between_turns')
            ui.label.assert_any_call('Tiempo agotado · jugada automática')

    def test_each_player_sees_only_their_own_clock_and_status(self):
        game = Game('TEST', turn_seconds=10)
        ana, luis = game.add_player('Ana'), game.add_player('Luis')
        with patch('MathGame1.time.monotonic', return_value=100), \
                patch('MathGame1.RNG.choice', return_value=(2, 3, 4)):
            game.start(ana.token)
            game.place(ana.token, POSITIONS[0], 2, game.turn)

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        for player, expected, other in (
                (ana, 'Turno completado o pasado', '⏱ 10 s'),
                (luis, '⏱ 10 s', 'Turno completado o pasado')):
            with self.subTest(player=player.name), \
                    patch.dict(TOKENS, {player.token: game}, clear=True), \
                    patch('MathGame1.ui') as ui, patch('MathGame1.draw_board'), \
                    patch('MathGame1.time.monotonic', return_value=100):
                ui.refreshable.side_effect = refreshable
                game_page(player.token)
                labels = [call.args[0] for call in ui.label.call_args_list]
                self.assertIn(expected, labels)
                self.assertNotIn(other, labels)

    def test_completed_turn_shows_progress_and_waits_for_each_player(self):
        game = Game('TEST')
        ana = game.add_player('Ana')
        luis = game.add_player('Luis')
        game.state = 'between_turns'
        game.roll = (2, 3, 4)
        game.turn = 1
        game.submitted.update((ana.token, luis.token))

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(TOKENS, {ana.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board:
            ui.refreshable.side_effect = refreshable
            game_page(ana.token)
            ui.linear_progress.assert_called_with(value=1, size='12px', show_value=False)
            board.assert_not_called()
            ui.label.assert_any_call('Turno completado. Pulsa para continuar.')
            ui.button.call_args.kwargs['on_click']()
            self.assertEqual(game.ready, {ana.token})
            self.assertEqual(game.state, 'between_turns')
            ui.label.assert_any_call('Esperando a que los demás jugadores continúen.')
            ui.label.assert_any_call('Jugadores preparados: 1/2')

    def test_skull_target_board_is_dark_and_progress_tracks_submissions(self):
        game = Game('TEST')
        ana = game.add_player('Ana')
        luis = game.add_player('Luis')
        game.state = 'playing'
        game.roll = (2, 3, 6)
        game.turn = 1
        game.targets[ana.token] = luis.token
        game.submitted.add(luis.token)

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(TOKENS, {ana.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board:
            ui.refreshable.side_effect = refreshable
            game_page(ana.token)
            ui.linear_progress.assert_called_with(value=0.5, size='12px', show_value=False)
            self.assertIs(board.call_args.args[0], luis.board)
            self.assertTrue(board.call_args.kwargs['skull_target'])

    def test_results_rank_players_and_open_only_requested_board(self):
        game = Game('TEST')
        ana = game.add_player('Ana')
        luis = game.add_player('Luis')
        maria = game.add_player('María')
        ana.board.update({(0, 2): 1, (0, 3): 2, (1, 4): 3})
        maria.board.update({(0, 2): 4, (0, 3): 5, (1, 4): 6})
        luis.board[(0, 2)] = SKULL
        game.state = 'finished'

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(TOKENS, {ana.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board:
            ui.refreshable.side_effect = refreshable
            game_page(ana.token)
            labels = [call.args[0] for call in ui.label.call_args_list]
            ranking = [label for label in labels if label.startswith(('1.', '3.'))]
            self.assertEqual(ranking, ['1.', '1.', '3.'])
            self.assertEqual([label for label in labels if label in ('Ana', 'María', 'Luis')],
                             ['Ana', 'María', 'Luis'])
            self.assertEqual([label for label in labels if label in ('🥇', '🥈', '🥉')], ['🥇', '🥇', '🥉'])
            self.assertIn('Ana, María', labels)
            self.assertNotIn('Jugador: Ana', labels)
            self.assertIn('= secuencias 0 + grupos 0 - calaveras 2', labels)
            ui.link.assert_called_with('Nueva partida', '/')
            ui.link.return_value.classes.assert_called_with('status-badge new-game-link font-bold')
            board.assert_not_called()
            buttons = {call.args[0]: call.kwargs['on_click'] for call in ui.button.call_args_list}
            ui.label.reset_mock()
            buttons['Ver tablero de Luis'](None)
            self.assertIs(board.call_args.args[0], luis.board)
            ui.label.assert_any_call('-2 puntos = secuencias 0 + grupos 0 - calaveras 2')
            ui.label.reset_mock()
            buttons['Ver tablero de Ana'](None)
            self.assertIs(board.call_args.args[0], ana.board)
            ui.label.assert_any_call('3 puntos = secuencias 3 + grupos 0 + calaveras 0')
            self.assertEqual(ui.dialog.return_value.clear.call_count, 2)
            self.assertEqual(ui.dialog.return_value.open.call_count, 2)

    def test_results_show_medals_for_first_three_distinct_places(self):
        game = Game('TEST')
        players = [game.add_player(name) for name in ('Ana', 'Luis', 'María', 'Eva')]
        path = ((0, 2), (0, 3), (1, 4), (2, 5))
        for player, length in zip(players, (4, 3, 2, 0)):
            player.board.update({position: index for index, position in enumerate(path[:length], start=1)})
        game.state = 'finished'
        with patch.dict(TOKENS, {players[0].token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board'):
            ui.refreshable.side_effect = lambda render: render
            game_page(players[0].token)
            labels = [call.args[0] for call in ui.label.call_args_list]
        self.assertEqual([label for label in labels if label in ('🥇', '🥈', '🥉')], ['🥇', '🥈', '🥉'])
        self.assertEqual([label for label in labels if label in ('1.', '2.', '3.', '4.')],
                         ['1.', '2.', '3.', '4.'])
        self.assertIn('🏆 Ganador', labels)

    def test_number_selection_and_penalty(self):
        game = Game('TEST')
        player = game.add_player('Ana')
        game.add_player('Luis')
        game.state = 'playing'
        game.roll = (2, 3, 4)
        game.turn = 1

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(TOKENS, {player.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board:
            ui.refreshable.side_effect = refreshable
            game_page(player.token)
            calls = ui.button.call_args_list
            self.assertEqual([call.args[0] for call in calls], [str(n) for n in range(1, 16)])
            self.assertIsNone(board.call_args.args[1])

            calls[1].kwargs['on_click'](None)
            self.assertIsNotNone(board.call_args.args[1])
            self.assertEqual(game.submitted, set())

            invalid_click = ui.button.call_args_list[-1].kwargs['on_click']
            with patch('MathGame1.RNG.choice', side_effect=lambda values: values[0]):
                invalid_click(None)
            self.assertIn(player.token, game.submitted)
            self.assertEqual(sum(value is not None for value in player.board.values()), 1)
            ui.notify.assert_called_once()

            invalid_click(None)
            self.assertEqual(sum(value is not None for value in player.board.values()), 1)

    def test_heart_allows_all_numbers_and_selection_resets_next_turn(self):
        game = Game('TEST')
        player = game.add_player('Ana')
        game.add_player('Luis')
        game.state = 'playing'
        game.roll = (2, 6, 4)
        game.turn = 1

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(TOKENS, {player.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board:
            ui.refreshable.side_effect = refreshable
            game_page(player.token)
            ui.button.call_args_list[-1].kwargs['on_click'](None)
            self.assertIsNotNone(board.call_args.args[1])
            self.assertEqual(game.submitted, set())
            position = next(pos for pos in POSITIONS if pos not in DOORS)
            board.call_args.args[1](position)
            self.assertEqual(player.board[position], 15)

            game.submitted.clear()
            game.turn += 1
            game.revision += 1
            ui.timer.call_args.args[1]()
            self.assertIsNone(board.call_args.args[1])

    def test_key_and_heart_selects_number_before_door(self):
        game = Game('TEST')
        player = game.add_player('Ana')
        game.add_player('Luis')
        game.state = 'playing'
        game.roll = (6, 6, 4)
        game.turn = 1

        def refreshable(render):
            wrapped = MagicMock(side_effect=render)
            wrapped.refresh.side_effect = render
            return wrapped

        with patch.dict(TOKENS, {player.token: game}, clear=True), \
                patch('MathGame1.ui') as ui, patch('MathGame1.draw_board') as board:
            ui.refreshable.side_effect = refreshable
            game_page(player.token)
            ui.button.call_args_list[-1].kwargs['on_click'](None)
            self.assertEqual(game.submitted, set())
            self.assertTrue(board.call_args.kwargs['doors_only'])
            door = next(iter(DOORS))
            board.call_args.args[1](door)
            self.assertEqual(player.board[door], 15)
            ui.notify.assert_not_called()


if __name__ == '__main__':
    unittest.main()
