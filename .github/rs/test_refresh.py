import copy
import unittest
from atlas import PAGE, records
from refresh import decide as classify_batch, assess, link, render, screen
from classifier import predict
from unittest.mock import Mock, patch


def decide(db,batch,online):
    ai=Mock()
    ai.classify.side_effect=lambda p:dict(label='method',field='title',evidence=p['t'])
    return classify_batch(db,batch,online,ai=ai,decisions=[])


sample=dict(source='Crossref ranking and selection',t='Fixed-budget ranking and selection for simulation optimization',a=['Test Author'],d='10.1234/test-rs-001',y=2025,kind='journal-article',j='Example journal',id='W999999999990')


class Tests(unittest.TestCase):
    def test_gates(self):
        ai=Mock()
        for label in ('unclear','review','other'):
            ai.classify.return_value=dict(label=label,field='title',evidence=sample['t'])
            out=[]
            self.assertFalse(assess(sample,ai,out))
            self.assertEqual(out[0]['action'],'review')
        ai.classify.return_value=dict(label='method',field='title',evidence='Ranking and selection')
        self.assertFalse(assess(dict(sample,t='Ranking and selection'),ai,[]))
        ai.classify.return_value=dict(label='application',field='abstract',evidence='We allocate simulation replications to improve the probability of correct selection.')
        self.assertTrue(assess(dict(sample,t='Ranking and selection in manufacturing',summary='We allocate simulation replications to improve the probability of correct selection.'),ai,[]))
        self.assertFalse(assess(dict(sample,t='Web page ranking and selection'),ai,[]))

    @patch('classifier.api')
    def test_invalid_evidence(self,api):
        api.return_value={'done':True,'message':{'content':'{"label":"method","evidence":4}'}}
        with self.assertRaises(ValueError):predict(['Paper'])

    def test_screen(self):
        self.assertTrue(screen(sample))
        self.assertFalse(screen(dict(sample,t='Web page ranking and selection for regression')))
        self.assertFalse(screen(dict(sample,t='Gene ranking and selection')))
        self.assertFalse(screen(dict(sample,j='<script>')))
        self.assertFalse(screen(dict(sample,t='Simulation ranking and selection',kind='dataset')))
        self.assertFalse(screen(dict(sample,d='javascript:alert(1)')))

    def test_domain(self):
        self.assertTrue(screen(dict(sample,t='Bayesian ranking and selection')))
        self.assertTrue(screen(dict(sample,t='Simulation budget allocation',summary='We maximize correct selection probability.')))
        self.assertFalse(screen(dict(sample,t='Best arm identification in linear bandits')))
        self.assertFalse(screen(dict(sample,t='Embryo ranking and selection via simulation optimization')))
        self.assertTrue(screen(dict(sample,t='排序选优的仿真预算分配方法')))
        self.assertFalse(screen(dict(sample,t='电商产品的排序与选择')))

    def test_merge(self):
        s=PAGE.read_text()
        old=records(s)
        pre=dict(sample,source='arXiv',d='10.48550/arxiv.2501.12345',j='arXiv',ax='2501.12345',ay=2025,pre=1,id='W999999999991')
        cn=dict(source='Wanfang',t='仿真排序选优的最优计算量分配',a=['作者甲'],cn='期刊',j='期刊甲',y=2025,
                wf='https://d.wanfangdata.com.cn/periodical/Test',r=[])
        pre['r']=[old[0]['id'],'W0000']
        batch=[pre,cn,pre]
        tmp=copy.deepcopy(old)
        changes,_=decide(tmp,batch,False)
        link(tmp,batch,changes,False)
        s=render(s,changes,['arXiv','Wanfang'],[])
        db=records(s)
        self.assertEqual(len(old)+2,len(db))
        self.assertEqual(db[-1]['r'],[old[0]['id']])
        self.assertEqual(db[-2]['t'],cn['t'])
        self.assertEqual(decide(db,batch,False)[0],[])
        changes,_=decide(db,[sample],False)
        out=render(s,changes,['Crossref (EN)'],['Wanfang'])
        self.assertNotIn('pre',records(out)[-1])
        self.assertEqual(records(out)[-1]['id'],pre['id'])
        self.assertEqual(records(out)[-1]['ax'],pre['ax'])
        self.assertEqual(records(out)[-1]['d'],sample['d'])
        self.assertEqual(out,render(out,[],['Crossref (EN)'],['Wanfang']))
        with self.assertRaises(ValueError):render(out,[],[],['Wanfang'])


if __name__=='__main__':unittest.main()
