"""Tests for the silverpalace-auto v1.0.21 pure strategy port.

Only pure card logic is exercised here: no UI, input, persistence or runner
imports.  Upstream cases are adapted to the package-relative layout of
``src/cardgame``.
"""
from collections import Counter
import random
import unittest
from unittest import mock

from src.cardgame import advise, es_play, es_value, market, planner, rollout, strategy
from src.cardgame.es_value import TARGETS, ValueShop


class KuratiStrategyTests(unittest.TestCase):
    def test_unseen_pool_has_two_copies_and_respects_seen(self):
        st = dict(moon_feather=True)
        pool = rollout.unseen([], st)
        self.assertEqual(Counter(c[1] for c in pool), {'M': 26, 'F': 26})
        self.assertEqual(set(Counter(pool).values()), {2})
        left = rollout.unseen(['7M', '7F'], dict(st, seen=['7M']))
        self.assertEqual((len(left), left.count('7M'), left.count('7F')), (49, 0, 1))
        self.assertEqual(len(set(rollout.unseen([], {}))), 52)
        self.assertEqual(rollout.unseen([], {}), strategy.unseen([], {}))

    def test_draw_uses_unseen_and_keeps_the_original_seen(self):
        cards = 'AS AM AR 9M 9R 7M 3R 2F'.split()
        seen = ['AM', '9M']
        st = dict(knowers=[], levels={}, plays=2, disc=2, seen=list(seen),
                  moon_feather=True)
        with mock.patch.object(strategy, 'unseen', wraps=strategy.unseen) as spy:
            first = strategy.draw(cards, st, 1000, 400)
        spy.assert_called_once()
        self.assertEqual(st['seen'], seen)
        self.assertEqual(cards, 'AS AM AR 9M 9R 7M 3R 2F'.split())
        random.seed(1)
        self.assertEqual(strategy.draw(cards, st, 1000, 400), first)
        random.seed(2)
        self.assertEqual(strategy.draw(cards, st, 1000, 400), first)

    def test_first_hand(self):
        cards = 'KF QF 7M 7M 7F 6F 5M 2M'.split()
        st = dict(moon_feather=True, levels={}, knowers=[], plays=4, disc=4)
        kind, idx, result = strategy.plan(cards, st, 150)
        self.assertEqual((kind, idx, result['分数']), ('play', [3, 4, 5], 183))
        self.assertEqual(rollout.without(cards, ['7M']).count('7M'), 1)
        self.assertEqual(rollout.without(cards, ['7M', '7M']).count('7M'), 0)

    def test_opening_redraw(self):
        cards = 'AF KM KF TM 9F 8M 4F 3M'.split()
        st = dict(levels={'三方': [60, 5]},
                  knowers=[dict(id='named', name='孪生之冠')],
                  plays=4, disc=4)
        self.assertEqual(strategy.plan(cards, st, 225)[0], 'play')
        st['moon_feather'] = True
        self.assertEqual(strategy.plan(cards, st, 225)[0], 'play')
        st['prefer_flush'] = True
        for plan in (strategy.plan, es_play.choose):
            act, idx, _ = plan(cards, st, 225)
            self.assertEqual(act, 'discard')
            self.assertEqual(idx, [2, 4, 6, 8])
            self.assertEqual(plan(cards, st, 200)[0], 'play')
        self.assertEqual(strategy.plan(cards, dict(st, disc=0), 225)[0], 'play')
        st['knowers'].append(dict(id='named', name='金月之冠'))
        self.assertEqual(strategy.plan(cards, st, 1000)[1], [1, 3, 5, 7])

    def test_real_flush_with_pair(self):
        st = dict(moon_feather=True, levels={'同族': [65, 9]},
                  knowers=[dict(id='named', name='孪生之冠')], plays=4, disc=4)
        cards = 'QM JM JF 9M 8M 8M 8F 5F'.split()
        kind, idx, best = strategy.plan(cards, st, 1650)
        self.assertEqual((kind, idx, best['分数']), ('play', [1, 2, 4, 5, 6], 1440))
        self.assertEqual(
            advise.evaluate(best['出牌'], dict(st, moon_feather=False))['分数'], 990)

    def test_improve_flush_without_losing_it(self):
        cards = 'AM KM QM 8M 4M 7F 5F 2F'.split()
        st = dict(moon_feather=True, prefer_flush=True, plays=4, disc=4,
                  levels={}, knowers=[])
        for plan in (strategy.plan, es_play.choose):
            self.assertEqual(plan(cards, st, 570)[:2], ('discard', [6, 7, 8]))
            self.assertEqual(plan(cards, st, 558)[0], 'play')
        st.update(disc=3, knowers=[dict(id='kuxiu', name='苦修')])
        self.assertEqual(strategy.plan(cards, st, 570)[0], 'play')

    def test_twin_crown_near_family_only_when_kurati_or_offline(self):
        hand = 'AM AM KM QM JM'.split()
        twin = dict(id='named', name='孪生之冠')
        st = dict(levels={'同族': [100, 10]}, knowers=[])
        plain = advise.evaluate(hand, st)
        self.assertEqual(plain['牌型'], '同族')
        kurati = dict(st, moon_feather=True)
        without_twin = advise.evaluate(hand, kurati)
        with_twin = advise.evaluate(hand, dict(kurati, knowers=[twin]))
        self.assertEqual(with_twin['牌型'], '同族')
        self.assertEqual(with_twin['分数'] - without_twin['分数'], 50 * 10)
        # Classic mode keeps the old rule: no bonus for a flush containing duplicates.
        classic_plain = advise.evaluate(hand, st)
        classic_twin = advise.evaluate(hand, dict(st, knowers=[twin]))
        self.assertEqual(classic_twin['分数'], classic_plain['分数'])
        # Offline/enhanced evaluation still enables the near-family rule.
        offline_plain = advise.evaluate(hand, dict(st, offline_eval=True))
        offline_twin = advise.evaluate(hand, dict(st, offline_eval=True, knowers=[twin]))
        self.assertEqual(offline_twin['分数'] - offline_plain['分数'], 50 * 10)
        # A true pair still scores even in classic mode.
        pair = 'AM AM KM KR 8S'.split()
        pair_plain = advise.evaluate(pair, st)
        pair_twin = advise.evaluate(pair, dict(st, knowers=[twin]))
        self.assertGreater(pair_twin['分数'], pair_plain['分数'])

    def test_probes_use_the_right_suit_pool(self):
        for two_suits, expected in [(True, 'MF'), (False, 'MRSF')]:
            hands = es_value.probe_hands(8, 4, 4, 16, False, two_suits)
            self.assertEqual({c[1] for hand in hands for c in hand}, set(expected))

    def test_shop_trial_is_opt_in_and_weights_can_be_explicit(self):
        desc = '月牙和蔷薇视为同一花色，雪花和羽毛视为同一花色。'
        ls = [dict(t='同心拉格', cx=646, cy=309), dict(t='提升同族等级', cx=646, cy=365),
              dict(t='同盟', cx=1186, cy=309), dict(t=desc, cx=1186, cy=365)]
        st = dict(knowers=[], moon_feather=True)
        self.assertEqual([row[1] for row in market.offers(st, ls)], ['同盟'])
        self.assertEqual(
            [row[1] for row in market.offers(dict(st, focus_shop=True), ls)],
            ['同心拉格'])
        # Explicit weights keep the classic weight table and do not trigger the
        # moon-feather focus filter, even when focus_shop is set.
        self.assertEqual(
            [row[1] for row in market.offers(dict(st, focus_shop=True), ls,
                                              weights=market.WEIGHTS)],
            ['同盟'])


class EsPlayTests(unittest.TestCase):
    def test_afu_six_keep_king_and_is_deterministic(self):
        cards = 'KF QR QS JF TR TF 7R 3R'.split()
        st = dict(plays=3, disc=2, money=9, cur_round='6/14',
                  seen='5R 6R 6F 8R 9S'.split(),
                  knowers=[dict(id='named', name=n)
                           for n in ['安可', '金月之冠', '双子之冠']],
                  levels={'连环': [100, 10], '三二互证': [85, 9]})
        action, idx, best = es_play.choose(cards, st, 3000)
        self.assertEqual((action, idx, best['分数']), ('play', [2, 3, 5, 6, 8], 1000))
        self.assertEqual(best['计分牌'], 'QR QS TR TF'.split())
        random.seed(1)
        first = es_play.choose(cards, st, 3000)
        random.seed(2)
        second = es_play.choose(cards, st, 3000)
        self.assertEqual(first, second)

    def test_safe_fallback_on_radiation(self):
        cards = 'AS AM AR 9M 9R 7M 3R 2F'.split()
        st = dict(knowers=[dict(id='radiate', name='辐射')], levels={},
                  plays=3, disc=2, seen=[])
        expected = planner.choose(cards, st, 50000)
        with mock.patch.object(es_play.mc, 'unseen',
                               side_effect=AssertionError('must not search')):
            self.assertEqual(es_play.choose(cards, st, 50000), expected)

    def test_safe_fallback_on_last_play_without_discards(self):
        cards = 'AS AM AR 9M 9R 7M 3R 2F'.split()
        st = dict(knowers=[], levels={}, plays=1, disc=0, seen=[])
        expected = planner.choose(cards, st, 50000)
        with mock.patch.object(es_play.mc, 'unseen',
                               side_effect=AssertionError('must not search')):
            self.assertEqual(es_play.choose(cards, st, 50000), expected)

    def test_safe_fallback_when_reference_already_passes(self):
        cards = 'AS AM AR 9M 9R 7M 3R 2F'.split()
        st = dict(knowers=[], levels={}, plays=3, disc=2, seen=[])
        expected = planner.choose(cards, st, 1)
        with mock.patch.object(es_play.mc, 'unseen',
                               side_effect=AssertionError('must not search')):
            self.assertEqual(es_play.choose(cards, st, 1), expected)


class EsValueTests(unittest.TestCase):
    def test_locked_instances(self):
        k = dict(name='镜中之冠', paid=5, fated=False)
        self.assertEqual(ValueShop.refund(k), 2)
        for change in [dict(fated=True), dict(fated=None),
                       dict(name='双射之冠'), dict(name='饱和集')]:
            self.assertIsNone(ValueShop.refund(dict(k, **change)))
        for k in [dict(name='安可', paid=None), dict(name='未知知情者', paid=5),
                  dict(name='安可', paid=99)]:
            self.assertIsNone(ValueShop.refund(dict(k, fated=False)))

    def test_buy_and_core_swap(self):
        shop = [dict(name='双射之冠', price=5)]
        empty = dict(knowers=[], slots=2, levels={}, max_disc=3, max_plays=3)
        self.assertEqual(ValueShop(empty, 20, 3, TARGETS).choose(shop, 0),
                         ('buy', 0, None))
        st = dict(knowers=[dict(name='镜中之冠', id='named', paid=5, fated=False)],
                  slots=1, levels={}, max_disc=3, max_plays=3)
        self.assertEqual(ValueShop(st, 3, 3, TARGETS).choose(shop, 0), ('swap', 0, 0))
        st['knowers'][0]['fated'] = True
        self.assertEqual(ValueShop(st, 9, 3, TARGETS).choose(shop, 0)[0], 'leave')

    def test_last_shop_core_competes_on_immediate_value(self):
        st = dict(knowers=[dict(name='同谋', id='named', paid=5, fated=False)],
                  slots=1, levels={}, max_disc=3, max_plays=3)
        for core in ('双射之冠', '饱和集'):
            for rerolls in (0, 2, 3):
                with self.subTest(core=core, rerolls=rerolls):
                    shop = [dict(name=core, price=5), dict(name='加冕', price=5)]
                    policy = ValueShop(st, 3, 13, TARGETS)
                    for gain, expected in ((-.2, 'leave'), (0, 'leave'), (.1, 'swap')):
                        with mock.patch.object(policy, 'value',
                                               side_effect=[.6, .6 + gain]):
                            self.assertEqual(policy.choose(shop[:1], rerolls)[0], expected)
                    with mock.patch.object(policy, 'value', side_effect=[.6, .7, .8]):
                        self.assertEqual(policy.choose(shop, rerolls), ('swap', 1, 0))
                    early = ValueShop(st, 3, 12, TARGETS)
                    with mock.patch.object(early, 'value', side_effect=[.6, .4, .8]):
                        self.assertEqual(early.choose(shop, rerolls), ('swap', 0, 0))

    def test_extra_refresh_only_at_final_shop(self):
        st = dict(knowers=[], slots=1, levels={}, max_disc=3, max_plays=3)
        for rnd, money, rerolls, expected in (
                (12, 100, 2, 'leave'), (12, 30, 1, 'reroll'), (12, 29, 1, 'leave'),
                (13, 6, 2, 'reroll'), (13, 5, 2, 'leave'), (13, 9, 5, 'reroll'),
                (14, 100, 0, 'leave')):
            with self.subTest(rnd=rnd, money=money, rerolls=rerolls):
                policy = ValueShop(st, money, rnd, TARGETS)
                with mock.patch.object(policy, 'value', return_value=0):
                    self.assertEqual(policy.choose([], rerolls)[0], expected)

    def test_allow_sell_false_skips_only_swaps(self):
        # A profitable core swap is skipped; the policy falls back to leaving.
        st = dict(knowers=[dict(name='镜中之冠', id='named', paid=5, fated=False)],
                  slots=1, levels={}, max_disc=3, max_plays=3)
        shop = [dict(name='双射之冠', price=5)]
        policy = ValueShop(st, 3, 3, TARGETS)
        self.assertEqual(policy.choose(shop, 0, allow_sell=True)[0], 'swap')
        with mock.patch.object(policy, 'value', side_effect=[.6, .8]):
            self.assertEqual(policy.choose(shop, 0, allow_sell=False),
                             ('leave', None, None))
        # Ordinary buys still work when selling is disabled.
        empty = dict(knowers=[], slots=2, levels={}, max_disc=3, max_plays=3)
        buying = ValueShop(empty, 20, 3, TARGETS)
        with mock.patch.object(buying, 'value', side_effect=[.0, 1.0]):
            self.assertEqual(buying.choose(shop, 0, allow_sell=False),
                             ('buy', 0, None))
        # Rerolls still work when selling is disabled.
        refreshing = ValueShop(dict(knowers=[], slots=1, levels={},
                                    max_disc=3, max_plays=3), 30, 3, TARGETS)
        with mock.patch.object(refreshing, 'value', return_value=0):
            self.assertEqual(refreshing.choose([], 0, allow_sell=False),
                             ('reroll', None, None))


class MarketKuratiTests(unittest.TestCase):
    def test_kurati_weights_are_additive_over_classic(self):
        self.assertEqual(market.WEIGHTS['同盟'], 12)
        self.assertEqual(market.KURATI_WEIGHTS['同盟'], 0)
        self.assertEqual(market.KURATI_WEIGHTS['饱和集'], 19)
        self.assertEqual(market.KURATI_WEIGHTS['亲与爱'], 19)
        self.assertEqual(market.KURATI_WEIGHTS['加冕'], 14)
        self.assertEqual(market.WEIGHTS['饱和集'], 10)

    def test_should_reroll(self):
        st = dict(offline_eval=True, cur_round='11/14', slots=6, knowers=[{}] * 3)
        self.assertTrue(market.should_reroll(st, 16, 2))
        self.assertFalse(market.should_reroll(st, 16, 2, refreshed=True))
        self.assertFalse(market.should_reroll(st, 16, 2, count_known=False))
        self.assertFalse(market.should_reroll(st, 14, 2))
        self.assertFalse(market.should_reroll(st, 16, 3))
        self.assertFalse(market.should_reroll(dict(st, slots=5), 16, 2))
        self.assertFalse(market.should_reroll(dict(st, cur_round='10/14'), 16, 2))
        self.assertTrue(market.should_reroll({}, 23, 0))
        self.assertFalse(market.should_reroll(dict(st, offline_eval=False), 16, 2))

    def test_sale_status_is_per_instance(self):
        self.assertIs(market.sale_status(dict(fated=True)), False)
        self.assertIs(market.sale_status(dict(desc='宿命：不可出售')), False)
        self.assertIs(market.sale_status(dict(desc='无法出售')), False)
        self.assertIs(market.sale_status(dict(desc='出售或保留')), False)
        self.assertIs(market.sale_status(dict(sellable=True)), True)
        self.assertIs(market.sale_status(dict(sellable=False)), False)
        self.assertIsNone(market.sale_status(dict(sellable=1)))
        self.assertIsNone(market.sale_status({}))

    def test_affordable(self):
        self.assertFalse(market.affordable(8, 5, 9, None))
        self.assertTrue(market.affordable(10, 5, 9, None))
        self.assertFalse(market.affordable(20, 19, 30, None))
        self.assertFalse(market.affordable(20, 0, 30, None))
        self.assertFalse(market.affordable(20, 5, 4, None))
        self.assertTrue(market.affordable(12, 5, 20, {'name': 'x'}))
        self.assertFalse(market.affordable(12, 5, 20, {'name': 'x'}, count=False))
        self.assertTrue(market.affordable(12, 5, 20, None, count=False))


if __name__ == '__main__':
    unittest.main()
