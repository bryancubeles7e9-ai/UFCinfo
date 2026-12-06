import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('results',Path(__file__).resolve().parents[1]/'scripts/reconcile-official-results.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
NOW=datetime(2026,10,18,6,tzinfo=timezone.utc)

def fight(red,blue):
    return f'''<div class="c-listing-fight"><div class="c-listing-fight__corner--red"><span class="c-listing-fight__corner-name--red">{red}</span><span class="c-listing-fight__outcome--win">Win</span></div><div class="c-listing-fight__corner--blue"><span class="c-listing-fight__corner-name--blue">{blue}</span></div><span class="method">KO/TKO</span><span class="round">2</span><span class="time">0:47</span></div>'''

def page():
    return '<div id="main-card"><span class="c-event-fight-card-broadcaster__time" data-timestamp="1792281600"></span>'+fight('Alpha','Beta')+fight('Nallo','Landwehr')+'</div>'

def event():
    return dict(id='test',date='2026-10-18T00:00:00Z',status='scheduled',source='https://www.ufc.com/event/test',bouts=[dict(red='Alpha',blue='Beta',winner=None)])

class OfficialResultsTests(unittest.TestCase):
    def test_recovers_missing_bout_and_keeps_other_saved_result(self):
        e=event(); e['bouts'].append(dict(red='Boser',blue='Diniz',winner='Boser',section='prelims'))
        bouts=m.completed_card(page(),e,NOW)
        self.assertEqual(len(bouts),3)
        self.assertEqual(bouts[1]['winner'],'Nallo')
        self.assertEqual(bouts[-1]['winner'],'Boser')
    def test_incomplete_or_wrong_card_preserves_data(self):
        e=event();feed={'events':[e]}
        m.reconcile(feed,lambda _:page().replace('c-listing-fight__outcome--win','not-finished'),NOW)
        self.assertEqual(e,event())
        self.assertEqual(feed['resultsVerification']['failedIds'],['test'])
        with self.assertRaises(ValueError):m.completed_card(page().replace('Alpha','Unrelated'),e,NOW)
    def test_static_page_without_results_is_read_in_a_browser(self):
        # UFC.com's static HTML can lag days behind; the same page rendered in a browser already has the results.
        static = page().replace('c-listing-fight__outcome--win','not-finished')
        e=event();feed={'events':[e]};rendered=[]
        m.reconcile(feed,lambda _:static,NOW,render_page=lambda ev:rendered.append(ev['id']) or page())
        self.assertEqual(rendered,['test'])
        self.assertEqual((e['status'],e['bouts'][0]['winner']),('completed','Alpha'))
        self.assertEqual(feed['resultsVerification']['verifiedIds'],['test'])
        # No browser available, or the rendered page incomplete too: nothing changes.
        for render in (lambda _:None, lambda _:static):
            e=event();feed={'events':[e]}
            m.reconcile(feed,lambda _:static,NOW,render_page=render)
            self.assertEqual(e,event())
        # A complete static page never opens the browser; other errors (wrong date) are not retried in it.
        m.reconcile({'events':[event()]},lambda _:page(),NOW,render_page=lambda _:self.fail('Browser opened'))
        m.reconcile({'events':[event()]},lambda _:page().replace('1792281600','1700000000'),NOW,render_page=lambda _:self.fail('Browser opened'))
    def test_verified_card_is_kept_while_the_static_page_catches_up(self):
        static = page().replace('c-listing-fight__outcome--win','not-finished')
        e=event();feed={'events':[e]}
        m.reconcile(feed,lambda _:page(),NOW)
        verified=dict(e)
        m.reconcile(feed,lambda _:static,NOW)
        self.assertEqual(e,verified)
        self.assertEqual(feed['resultsVerification']['failedIds'],[],'Not a failure')
    def test_date_mismatch_rejected(self):
        with self.assertRaises(ValueError):m.completed_card(page().replace('1792281600','1700000000'),event(),NOW)

    def test_removed_announced_fight_does_not_reappear_after_results(self):
        e=event(); e['bouts'].append(dict(red='Old', blue='Opponent', winner=None))
        feed={'events':[e]}
        m.reconcile(feed,lambda _:page(),NOW)
        self.assertEqual(len(e['bouts']),2)
        self.assertNotIn('Old',[b['red'] for b in e['bouts']])
        self.assertEqual(e['cardChanges'][0]['kind'],'removed-from-card')
        self.assertEqual(feed['resultsVerification']['failedIds'],[])

    def test_cancelled_and_postponed_cards_are_not_resurrected(self):
        for status in ('cancelled','postponed'):
            e=event();e['status']=status
            m.reconcile({'events':[e]},lambda _:self.fail('Inactive card fetched'),NOW)
            self.assertEqual(e['status'],status)

    def test_truncated_official_card_preserves_previous_card(self):
        e=event()
        e['bouts'] += [dict(red=str(i),blue=str(i)+'b',winner=None) for i in range(8)]
        with self.assertRaisesRegex(ValueError,'truncated'):
            m.completed_card(page(),e,NOW)

if __name__=='__main__':unittest.main()
