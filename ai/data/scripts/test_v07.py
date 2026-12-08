"""Boundary and generator contract tests. No evaluation utterances."""
import unittest,json
from v07_tools import *
from v07 import legacy_check
from build_v07 import build as real_build, check_holds
# Synthetic fixtures explicitly carry an empty, revision-bound holds registry.
def build(rows,flagged,review,additions,source_hash):
    return real_build(rows,flagged,review,additions,source_hash,holds={'schema_revision':REVISION,'source_sha256':source_hash,'holds':[]})

class SchemaTests(unittest.TestCase):
    def good(self,t,c=None,**f):
        o=output(t,c,**f);self.assertIsNone(parse(o),o);self.assertTrue(explain(o));return o
    def bad(self,t,c=None,**f):self.assertIsNotNone(parse(output(t,c,**f)))
    def test_posture_reset_contract(self):
        for purpose in ['none','read','tv','rest','sleep','all']:
            for confirm in ['yes','no']:self.good('maum_0','reset_default',purpose=purpose,confirm=confirm)
        self.bad('maum_0','reset_default',purpose='unknown',confirm='no')
        self.bad('maum_0','call',purpose='all',confirm='no')
        self.bad('maum_0','set_default',purpose='all',confirm='no')
        self.assertIn('저장 자세 전체',explain(output('maum_0','reset_default',purpose='all',confirm='no')))
        self.bad('maum_0','reset_default',purpose='none',confirm='none')
        self.good('maum_0','cancel_target_move')
        self.assertIsNotNone(parse('<maum_0>(command=cancel_target_move, purpose=read)<maum_end>'))
        self.assertIsNotNone(parse('<maum_0>(command=reset_default)<maum_end>'))

    def test_stop_cancel_revision(self):
        from v07.spec import FUNC_DESC
        self.assertNotIn("'싫어'=no", FUNC_DESC['maum_2'])
        self.assertNotIn('uses contextual', FUNC_DESC['maum_0'])
        a=explain(output('maum_0','halt',mode='motion'))
        b=explain(output('maum_0','halt',mode='contextual'))
        self.assertEqual(a,b)
        self.assertIn('정지 상태 유지',a)
        o=self.good('maum_2','request',operation='cancel',target='none',date='none',time='none')
        self.assertIn('무엇을 취소할까요?',explain(o))
        self.bad('maum_2','request',operation='cancel',target='none',date='today',time='none')
        self.bad('maum_2','request',operation='cancel',target='none',date='none',time='00:10')

    def test_new_contracts(self):
        self.good('maum_0','halt',mode='motion');self.good('maum_0','halt',mode='contextual')
        self.good('maum_0','adjust',part='head',direction='context_up',amount='small',amount_type='delta',confirm='yes')
        self.bad('maum_0','adjust',part='none',direction='context_up',amount='small',amount_type='delta',confirm='yes')
        self.bad('maum_0','adjust',part='head',direction='context_up',amount='20',amount_type='delta',confirm='no')
        f=dict(purpose='none',date='none',ampm='none',time='00:40',time_type='relative',confirm='no')
        self.good('maum_0','change_reserve',**f)
        self.bad('maum_0','change_reserve',**{**f,'date':'tomorrow'})
        self.bad('maum_0','change_reserve',**{**f,'ampm':'pm'})
        self.good('maum_1','skip',target='all',target_ampm='none',target_days='none',date='this_weekend',confirm='no')
        self.good('maum_1','delete',target='none',target_ampm='none',target_days='none',date='+2',state='enabled')
        self.bad('maum_1','delete',target='none',target_ampm='none',target_days='none',date='this_weekend',state='any')
        for t in ['none','00:01','00:30','00:31','02:00','24:00']:self.good('maum_1','delay_active',time=t)
        for t in ['00:00','00:88','24:30','25:00']:self.bad('maum_1','delay_active',time=t)
        for ty,vs in {'duration':['00:30','01:28','24:00'],'relative_time':['00:15'],'selection':['all'],'level':['one','two','up','down'],'wait':['none']}.items():
            for v in vs:self.good('maum_2',type=ty,value=v)
        for ty,v in [('duration','pm_01:00'),('duration','00:88'),('wait','yes'),('level','three')]:self.bad('maum_2',type=ty,value=v)
        self.good('maum_2','select_alarm',target='06:00',target_ampm='none',target_days='none',date='tomorrow')
        self.bad('maum_2','select_alarm',target='none',target_ampm='none',target_days='none',date='none')
        self.bad('maum_2','select_alarm',target='all',target_ampm='none',target_days='none',date='none')
        for op in ['delay','advance','delete','skip','cancel']:
            self.good('maum_2','request',operation=op,target='none',date='today' if op=='skip' else 'none',time='00:20' if op in ('delay','advance') else 'none')
        self.bad('maum_2','request',operation='delete',target='all',date='none',time='00:20')
        self.bad('maum_2','request',operation='delay',target='none',date='today',time='00:20')
    def test_context_reference_and_holds(self):
        for value in ['choose','keep']:self.good('maum_2',type='reference',value=value)
        self.bad('maum_2',type='reference',value='save')
        self.bad('maum_2',type='reference',value='none')
        base={'schema_revision':REVISION,'source_sha256':'hash','holds':[]}
        check_holds(base,'hash')
        for bad in [None,{}, {**base,'holds':[{'id':'x'}]}, {**base,'source_sha256':'stale'}, {**base,'schema_revision':'old'}]:
            with self.assertRaises(ValueError):check_holds(bad,'hash')
        with self.assertRaisesRegex(ValueError,'Unresolved holds'):
            real_build([],[],{},[],'hash',holds={**base,'holds':[{'id':'x'}]})
    def test_legacy_isolation(self):
        old='<maum_0>(command=halt)<maum_end>'
        self.assertIsNone(legacy_check.parse(old));self.assertIsNotNone(parse(old))
        self.assertEqual({t for t,c in SPEC},{'maum_0','maum_1','maum_2','maum_3','maum_4','General_Conversation'})
    def test_existing_all_structural_shapes(self):
        rows=json.loads((ROOT/'ai/data/datasets/v0.6/train.json').read_text())
        for _,o,q in rows:self.assertIsNone(parse(structural(o)),q)
    def test_generator_gate_and_reproducibility(self):
        old='<maum_0>(command=halt)<maum_end>'
        rows=[{'id':'fixture','utterance':'테스트용 동작 중지 표현','output':old}];flags=[{'id':'fixture'}]
        with self.assertRaises(ValueError):build(rows,flags,{'schema_revision':REVISION,'source_sha256':'hash','decisions':[]},[],'hash')
        review={'schema_revision':REVISION,'source_sha256':'hash','decisions':[{'id':'fixture','old_output':old,'output':output('maum_0','halt',mode='motion'),'reason':'explicit motion stop'}]}
        a=build(rows,flags,review,[],'hash');self.assertEqual(a,build(rows,flags,review,[],'hash'))
        with self.assertRaises(ValueError):build(rows,flags,review,[],'different')
        with self.assertRaisesRegex(ValueError,'Duplicate utterances'):build(rows,flags,review,[{'id':'new','utterance':'테스트용동작중지표현','output':output('maum_0','halt',mode='motion')}], 'hash')
        text=text_row(a[0][0]['output'],rows[0]['utterance'])
        self.assertTrue(text['completion'].startswith(a[0][0]['output']+'\nFunction description:'))
        self.assertIn(rows[0]['utterance'],text['prompt'])
    def test_consent_contract(self):
        for c,fields in SPEC.items():
            if c[0] != 'maum_0': continue
            names=[n for n,_,_ in fields]
            if c[1] in CONFIRM_POSTURE_COMMANDS:self.assertIn('confirm',names)
            if c[1]=='halt':self.assertNotIn('confirm',names)
        direct=self.good('maum_0','call',purpose='rest',confirm='no')
        proposal=self.good('maum_0','call',purpose='rest',confirm='yes')
        self.assertNotEqual(explain(direct),explain(proposal))
        self.bad('maum_0','adjust',part='head',direction='context_up',amount='small',amount_type='delta',confirm='no')
        self.assertIsNotNone(parse('<maum_0>(command=call, purpose=rest)<maum_end>'))
        self.bad('maum_0','call',purpose='rest',confirm='none')
        self.assertIn('posture_explicit_request_vs_consent',review_reasons('fixture',proposal))
        old='<maum_0>(command=call, purpose=rest)<maum_end>'
        self.assertIn('confirm=yes',structural(old))
        fixture=[{'id':'consent-fixture','utterance':'테스트 입력','output':old}]
        stale={'source_sha256':'hash','decisions':[]}
        with self.assertRaisesRegex(ValueError,'schema_revision'):build(fixture,[],stale,[],'hash')
        current={'schema_revision':REVISION,'source_sha256':'hash','decisions':[]}
        with self.assertRaisesRegex(ValueError,'not reviewed'):build(fixture,[{'id':'consent-fixture'}],current,[],'hash')
        current['decisions']=[{'id':'consent-fixture','old_output':old,'output':old,'reason':'stale fields'}]
        with self.assertRaisesRegex(ValueError,'값 이름'):build(fixture,[{'id':'consent-fixture'}],current,[],'hash')
        from build_v07 import prepare, SOURCE
        rows, flags=prepare(SOURCE)
        needed={r['id'] for r in rows if split(r['output'])[0]=='maum_0' and split(r['output'])[1].get('command') in CONFIRM_POSTURE_COMMANDS}
        self.assertTrue(needed <= {r['id'] for r in flags})
    def test_frozen_evaluation_requires_review(self):
        # Old projections stay immutable. Only newly required consent shapes may fail.
        p=ROOT/'ai/data/datasets/v0.7-evaluation-review'
        outs=[]
        for fn in ['dev1100.json','user146.json']:
            outs += [o for _,o,q in json.loads((p/fn).read_text())]
        outs += [r['output'] for r in json.loads((p/'eval300-rows.json').read_text())]
        affected=0
        for o in outs:
            tok,f=split(o)
            if tok=='maum_0' and f.get('command') in CONFIRM_NEW_COMMANDS:
                self.assertIsNotNone(parse(o));affected+=1
            else:self.assertIsNone(parse(o));self.assertTrue(explain(o))
        self.assertGreater(affected,0)
if __name__=='__main__':unittest.main()
