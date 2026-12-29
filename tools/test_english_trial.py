"""Offline canaries for trial evidence. All receipt mutations are confined to memory."""
from copy import deepcopy
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
import unittest
from unittest.mock import patch

import english_trial as trial
from english_trial import D, sha

TAG = '0013-0013.json'
IDX = '13'
KEY = 'demo_desc'
ROW = dict(key=KEY, id=13, zh='他曾经服役。', sha=sha('他曾经服役。'), keys=[KEY,'alias_desc'],
           scope='脚本', priority='未触发', names={})
TEXT = 'He served in the army.'
FINAL = 'He worked in the army.'


def receipt(data, role):
    return dict(model=role, job=sha(role), effort='medium', provider='fixture', code=0,
                usage={'input_tokens':100,'output_tokens':12}, seconds=1.25,
                started='2026-12-27T09:00:00+08:00', ended='2026-12-27T09:00:01+08:00', data=data)


def add_reviews(docs, folder, text):
    for role in 'zeb':
        code = sha(role+ROW['sha']+text)[:8]
        audit = dict(status='ok', issues=[], check='Reviewed in fixture')
        p = D/'reviews'/folder/role
        docs[p/TAG] = receipt({code:audit},role)
        docs[p/'indexed'/TAG] = {IDX:dict(**audit, code=code, en_sha=sha(text), zh_sha=ROW['sha'])}


def add_round(docs, n, pick='a', risk='none', verdict='accept'):
    label = 'timed-r'+str(n)
    key = sha(ROW['sha']+str(n))[:8]
    order = ['x','y'] if n==1 else ['timed-r1']
    Random(key).shuffle(order)
    edits = [] if n==1 else [['served','worked']]
    text = TEXT if n==1 else FINAL
    choice = dict(pick=pick, risk=risk, reason='Choice in fixture', edits=edits)
    docs[D/'decisions'/label/TAG] = receipt({key:choice},'editor')
    w = D/'working'
    docs[w/('selection'+str(n))/TAG] = {
        IDX:dict(**choice, writer=order[0], code=key, en_sha=sha(text), zh_sha=ROW['sha'])}
    docs[w/label/TAG] = {IDX:text}
    add_reviews(docs,label,text)
    key = sha(text+ROW['sha'])[:8]
    result = dict(verdict=verdict, why='Ruling in fixture', issues=[] if verdict=='accept' else ['review'])
    docs[D/'adjudication'/label/TAG] = receipt({key:result},'judge')
    docs[w/('judge'+str(n))/TAG] = {
        IDX:dict(**result, code=key, en_sha=sha(text), zh_sha=ROW['sha'], quarantine=False)}


class TrialEvidence(unittest.TestCase):
    def setUp(self):
        self.docs = {}
        self.identity = dict(id=13,identity_review=False)
        # Deliberately identical wording. Comparing strings alone cannot reveal a writer swap.
        for writer in ('x','y'):
            self.docs[D/'drafts'/writer/TAG] = receipt({IDX:TEXT},writer)
            add_reviews(self.docs,writer,TEXT)
        add_round(self.docs,1, verdict='revise')
        add_round(self.docs,2)
        self.enterContext(patch.object(trial,'load',side_effect=lambda p:deepcopy(self.docs[p])))
        self.enterContext(patch.object(Path,'exists',lambda path:path in self.docs))
        self.enterContext(patch.object(Path,'glob',return_value=[]))

    def reconcile(self):
        return trial.reconcile(ROW,TAG,self.identity)

    def test_replay_and_fail_on_wrong_choice(self):
        found = self.reconcile()
        self.assertEqual((found['verdict'],found['en_sha']),('reviewed',sha(FINAL)))
        self.assertFalse(found['admitted'])
        sel = self.docs[D/'working/selection1'/TAG][IDX]
        sel['writer'] = 'x' if sel['writer']=='y' else 'y'
        with self.assertRaisesRegex(ValueError,'Wrong writer'):
            self.reconcile()

    def test_second_round_has_no_b(self):
        add_round(self.docs,2,pick='b')
        with self.assertRaisesRegex(ValueError,'Bad choice'):
            self.reconcile()

    def test_inherit_holds(self):
        for change in (dict(pick='hold'),dict(risk='identity'),dict(verdict='hold')):
            with self.subTest(change=change):
                add_round(self.docs,1,**change)
                result = self.reconcile()
                self.assertEqual(result['verdict'],'hold')
                self.assertTrue(result['stages'][1]['hold_reasons'])
        add_round(self.docs,1,risk='source')
        self.assertEqual(self.reconcile()['verdict'],'reviewed')
        self.identity['identity_review'] = True
        self.assertEqual(self.reconcile()['verdict'],'hold')

    def test_quarantine_and_orphan_round(self):
        self.docs[D/'working/judge1'/TAG][IDX]['quarantine'] = True
        self.assertEqual(self.reconcile()['verdict'],'hold')
        del self.docs[D/'working/judge1'/TAG]
        with self.assertRaisesRegex(ValueError,'Round 2'):
            self.reconcile()

    def test_candidate_and_audit_hash(self):
        self.docs[D/'working/timed-r2'/TAG][IDX] = TEXT
        with self.assertRaisesRegex(ValueError,'Repaired text mismatch'):
            self.reconcile()
        self.docs[D/'working/timed-r2'/TAG][IDX] = FINAL
        self.docs[D/'reviews/timed-r2/e/indexed'/TAG][IDX]['en_sha'] = sha(TEXT)
        with self.assertRaisesRegex(ValueError,'Stale'):
            self.reconcile()

    def test_extraneous_label(self):
        self.docs[D/'adjudication/timed-r2'/TAG]['data']['00000000'] = {}
        with self.assertRaisesRegex(ValueError,'labels'):
            self.reconcile()

    def test_exports(self):
        report = {'items':[self.reconcile()]}
        self.docs[D/'catalog.json'] = [ROW]*13
        self.docs[D/'identity/index.json'] = {KEY:self.identity}
        self.docs[D/'text-reviewed.json'] = {KEY:FINAL}
        self.docs[D/'text-quarantine.json'] = {}
        status = dict(stage='timed-r2',en_sha=sha(FINAL),zh_sha=ROW['sha'],status='reviewed')
        links = {key:dict(status='reviewed',representative=KEY,id=13) for key in ROW['keys']}
        self.docs[D/'key-status.json'] = dict(approval=False,groups={KEY:status},keys=links)
        self.assertEqual(trial.verify_exports(report),{'reviewed':1})
        self.docs[D/'text-reviewed.json'][KEY] = TEXT
        with self.assertRaisesRegex(ValueError,'Wrong export'):
            trial.verify_exports(report)
        self.docs[D/'text-reviewed.json'][KEY] = FINAL
        links['alias_desc']['status'] = 'hold'
        with self.assertRaisesRegex(ValueError,'alias drift'):
            trial.verify_exports(report)
        self.docs[D/'text-quarantine.json'][KEY] = FINAL
        with self.assertRaisesRegex(ValueError,'conflict'):
            trial.verify_exports(report)

    def test_resolution_requires_previous_hash(self):
        change = dict(id=13,key=KEY,sha=ROW['sha'],previous=sha(TEXT),en=FINAL,en_sha=sha(FINAL))
        with self.assertRaisesRegex(ValueError,'Stale resolution'):
            trial.checked_resolution(change,ROW,sha('different'))


class AttemptAccounting(unittest.TestCase):
    def test_match_attempt_markers(self):
        attempt = '1'*32
        folder = D/'reviews/timed-r1/z'
        name = '0013-0022-'+attempt+'.json'
        failed = dict(receipt({},'writer'), attempt_id=attempt, reason='timeout', usage={})
        marker = dict(phase='0013-0022', started=failed['started'], job=failed['job'], id=attempt)
        docs = {folder/'attempts'/name:marker}
        def scan():
            with patch.object(Path,'rglob',lambda p,_:[f for f in docs if f.is_relative_to(p)]), \
                 patch.object(trial,'load',side_effect=docs.__getitem__):
                return trial.count_receipts([ROW]*22,defaultdict(Counter))
        self.assertEqual(scan()[-1],[attempt])
        docs[folder/'failed'/name] = failed
        visits,_,_,unsettled = scan()
        self.assertEqual(unsettled,[])
        self.assertEqual(trial.aggregate(visits['reviews'])['unknown_usage'],1)
        marker['job'] = sha('wrong')
        with self.assertRaisesRegex(ValueError,'markers'):
            scan()

    def test_receipt_payload_drift(self):
        rec = dict(receipt({'13':'updated'},'writer'),attempt_id='2'*32,data_sha=sha('original'))
        with self.assertRaisesRegex(ValueError,'Payload drift'):
            trial.validate_attempt(rec,'altered',False)

    def test_separate_attempts_and_duplicated_failure(self):
        success = receipt({'x':'example'},'writer')
        failure = dict(success,reason='parse failure',started='2026-12-27T08:59:59+08:00')
        seen = {}
        self.assertTrue(trial.record_attempt(seen,failure,'attempt 1',True))
        self.assertFalse(trial.record_attempt(seen,deepcopy(failure),'copied failure',True))
        self.assertTrue(trial.record_attempt(seen,success,'attempt 2',False))
        result = trial.aggregate([failure,success])
        self.assertEqual((result['calls'],result['failed'],result['input_tokens']),(2,1,200))
        self.assertEqual(result['failed_usage']['output_tokens'],12)
        with self.assertRaisesRegex(ValueError,'Conflicting'):
            trial.record_attempt(seen,dict(failure,seconds=2),'mutated attempt 1',True)

    def test_unknown_or_bad_usage(self):
        data = receipt({},'writer')
        failure = dict(data,usage={},reason='timeout')
        self.assertTrue(trial.record_attempt({},failure,'timeout',True))
        self.assertEqual(trial.aggregate([failure])['unknown_usage'],1)
        with self.assertRaisesRegex(ValueError,'Bad receipt'):
            trial.record_attempt({},dict(data,usage={}),'empty',False)
        data['usage']['output_tokens'] = -1
        with self.assertRaisesRegex(ValueError,'Bad usage'):
            trial.record_attempt({},data,'invalid',False)


if __name__ == '__main__':
    unittest.main()
