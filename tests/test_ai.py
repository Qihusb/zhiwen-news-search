import json
import unittest
from unittest.mock import patch
import qa
import app
import launch
import requests
import search

DOCS=[{'id':11,'title':'养老报道','source':'新闻社','published':'2026-01-01',
       'body':'养老服务平台计划今年投入使用。政府还将优化补贴申请流程。'},
      {'id':12,'title':'第二篇报道','source':'新闻社','published':'2026-01-02',
       'body':'养老服务机构将增加上门照护服务。'}]

class EvidenceTests(unittest.TestCase):
    def response(self,claims):return json.dumps({'claims':claims},ensure_ascii=False)

    def test_chat_analysis_is_marked_and_requires_real_evidence(self):
        raw=self.response([{'kind':'analysis','source':1,'text':'这可能让申请更便利。','quote':'政府还将优化补贴申请流程。'},
                           {'kind':'analysis','source':1,'text':'可能会取消补贴。','quote':'虚构的政策内容不存在。'}])
        with patch.object(qa,'generate',return_value=raw) as generate:
            result=qa.evidence_answer(DOCS,'补贴政策','deepseek',chat=True)
        self.assertEqual(len(result['claims']),1)
        self.assertEqual(result['claims'][0]['kind'],'analysis')
        self.assertEqual(result['claims'][0]['evidence'][0]['doc_id'],11)
        self.assertIn('明确区分分析与报道事实',generate.call_args.args[0][0]['content'])

    def test_chat_summary_requires_a_verified_source(self):
        raw=self.response([{'kind':'lead','source':1,'text':'政府将优化申请流程。','quote':'政府还将优化补贴申请流程。'},
                           {'kind':'summary','source':1,'text':'这有助于简化办理。','quote':'政府还将优化补贴申请流程。'},
                           {'kind':'summary','source':2,'text':'财政增加100元。','quote':'养老服务机构将增加上门照护服务。'}])
        with patch.object(qa,'generate',return_value=raw):
            result=qa.evidence_answer(DOCS,'养老措施','deepseek',chat=True)
        self.assertEqual([c['kind'] for c in result['claims']],['lead','summary'])
        self.assertTrue(all(c['evidence'][0]['doc_id']==11 for c in result['claims']))

    def test_accept_only_exact_quote_from_matching_source(self):
        raw=self.response([{'source':1,'quote':'政府还将优化补贴申请流程。'},
                           {'source':2,'quote':'政府还将优化补贴申请流程。'},
                           {'source':1,'quote':'政府还将取消补贴申请流程。'},
                           {'source':8,'quote':'政府还将优化补贴申请流程。'}])
        with patch.object(qa,'generate',return_value=raw):r=qa.evidence_answer(DOCS,'养老补贴有哪些措施','deepseek')
        self.assertEqual(r['status'],'ok')
        self.assertEqual(len(r['claims']),1)
        self.assertEqual(r['claims'][0]['text'],'政府还将优化补贴申请流程。')
        self.assertEqual(r['claims'][0]['evidence'][0]['doc_id'],11)

    def test_wrong_source_number_can_be_repaired_only_for_unique_exact_match(self):
        quote='养老服务机构将增加上门照护服务。'
        with patch.object(qa,'generate',return_value=self.response([{'source':1,'quote':quote}])):
            result=qa.evidence_answer(DOCS,'养老服务措施','local')
        self.assertEqual(result['claims'][0]['evidence'][0]['doc_id'],12)

    def test_summary_must_have_a_real_quote_and_no_invented_number(self):
        data={'claims':[{'source':1,'text':'政府将优化补贴申请。','quote':'政府还将优化补贴申请流程。'},
                        {'source':1,'text':'政府增加100万元补贴。','quote':'政府还将优化补贴申请流程。'}]}
        with patch.object(qa,'generate',return_value=json.dumps(data,ensure_ascii=False)):
            result=qa.evidence_answer(DOCS,'有哪些措施','deepseek')
        self.assertEqual([c['text'] for c in result['claims']],['政府将优化补贴申请。'])

    def test_heading_is_optional_and_cannot_invent_numbers(self):
        raw=self.response([{'source':1,'heading':'补贴申请','text':'政府将优化申请流程。','quote':'政府还将优化补贴申请流程。'},
                           {'source':2,'heading':'增加100家','text':'养老机构增加上门服务。','quote':'养老服务机构将增加上门照护服务。'}])
        with patch.object(qa,'generate',return_value=raw):result=qa.evidence_answer(DOCS,'养老措施','deepseek')
        self.assertEqual(len(result['claims']),1)
        self.assertEqual(result['claims'][0]['heading'],'补贴申请')

    def test_lead_requires_valid_evidence_and_is_not_a_freeform_summary(self):
        raw=self.response([{'kind':'lead','source':1,'text':'政府将优化补贴申请。','quote':'政府还将优化补贴申请流程。'},
                           {'kind':'lead','source':2,'text':'养老机构增加上门服务。','quote':'养老服务机构将增加上门照护服务。'}])
        with patch.object(qa,'generate',return_value=raw):result=qa.evidence_answer(DOCS,'养老措施','deepseek')
        self.assertEqual([c['kind'] for c in result['claims']],['lead','detail'])
        self.assertEqual(result['claims'][0]['evidence'][0]['doc_id'],11)

    def test_missing_or_invalid_output_is_insufficient(self):
        for raw in ('not json',self.response([]),self.response([{'source':1,'quote':'虚构的月球养老院开始运营。'}])):
            with self.subTest(raw=raw),patch.object(qa,'generate',return_value=raw):
                r=qa.evidence_answer(DOCS,'月球养老院何时运营','local')
                self.assertEqual(r['status'],'insufficient' if raw==self.response([]) else 'unverified')
                self.assertFalse(r['claims'])

class ApiTests(unittest.TestCase):
    def setUp(self):self.client=app.app.test_client()

    def test_chat_uses_rewritten_query_and_selected_hybrid_articles(self):
        candidate=dict(DOCS[0],snippet='养老服务平台计划今年投入使用。',rank_score=0.3)
        analysis={'query':'养老补贴有什么措施','keywords':['养老','补贴'],'fallback':False}
        answer={'answer':'','claims':[{'text':'政府优化补贴申请。','evidence':[{'doc_id':11,'quote':'政府还将优化补贴申请流程。'}]}],'status':'ok'}
        with patch.object(qa,'analyze_question',return_value=analysis) as analyze,patch.object(app.catalog,'search',return_value={'items':[candidate]}) as searcher,patch.object(qa,'select_articles',return_value=[11]) as select,patch.object(app,'get_article',return_value=DOCS[0]),patch.object(qa,'evidence_answer',return_value=answer) as generate:
            response=self.client.post('/api/chat',json={'question':'有哪些措施？','history':['养老补贴'],'model':'deepseek'})
        self.assertEqual(response.status_code,200)
        analyze.assert_called_once_with('有哪些措施？',['养老补贴'],'deepseek')
        self.assertEqual(searcher.call_args.args[0]['mode'],'hybrid')
        self.assertEqual(searcher.call_args.args[0]['q'],analysis['query'])
        self.assertEqual(searcher.call_args.kwargs['limit'],100)
        select.assert_called_once_with(analysis['query'],[candidate],'deepseek')
        generate.assert_called_once_with([DOCS[0]],analysis['query'],'deepseek',chat=True)
        self.assertEqual(response.json['articles'][0]['id'],11)
        self.assertEqual(response.json['claims'][0]['evidence'][0]['doc_id'],11)

    def test_chat_rejects_invalid_history(self):
        self.assertEqual(self.client.post('/api/chat',json={'question':'追问','history':['a']*4}).status_code,400)

    def test_stream_reports_real_stages_and_result(self):
        candidate=dict(DOCS[0],snippet='养老服务平台计划今年投入使用。',rank_score=0.3)
        analysis={'query':'养老服务','keywords':['养老'],'fallback':False}
        with patch.object(qa,'analyze_question',return_value=analysis),patch.object(app.catalog,'search',return_value={'items':[candidate]}),patch.object(qa,'select_articles',return_value=[11]),patch.object(app,'get_article',return_value=DOCS[0]),patch.object(qa,'evidence_answer',return_value={'answer':'回答','claims':[],'status':'ok'}):
            response=self.client.post('/api/chat/stream',json={'question':'养老服务','model':'deepseek'})
            events=[json.loads(block[6:]) for block in response.get_data(as_text=True).strip().split('\n\n')]
        self.assertEqual(response.status_code,200)
        self.assertEqual([e['stage'] for e in events if e['type']=='progress' and e['state']=='done'],['分析问题','混合检索','筛选报道','读取报道','生成回答并校验引用'])
        self.assertEqual(events[1]['keywords'],['养老'])
        self.assertEqual(events[-1]['type'],'result')
        self.assertGreaterEqual(events[-1]['total_seconds'],0)

    def test_local_chat_falls_back_to_relevance_order_if_selector_fails(self):
        candidate=dict(DOCS[0],snippet='养老服务平台计划今年投入使用。',rank_score=0.3)
        analysis={'query':'养老服务','keywords':['养老'],'fallback':False}
        with patch.object(qa,'analyze_question',return_value=analysis),patch.object(app.catalog,'search',return_value={'items':[candidate]}),patch.object(qa,'select_articles',side_effect=RuntimeError('筛选失败')),patch.object(app,'get_article',return_value=DOCS[0]),patch.object(qa,'evidence_answer',return_value={'answer':'依据不足','claims':[],'status':'insufficient'}) as answer:
            response=self.client.post('/api/chat',json={'question':'养老服务','model':'local'})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json['selection'],'retrieval')
        self.assertEqual(response.json['articles'][0]['id'],11)
        self.assertEqual(answer.call_args.args[2],'local')

    def test_question_analysis_handles_invalid_output(self):
        with patch.object(qa,'generate',return_value='not json'):
            result=qa.analyze_question('有哪些措施？',['养老补贴'],'deepseek')
        self.assertEqual(result,{'query':'有哪些措施？','keywords':[],'fallback':True})

    def test_default_and_explicit_model(self):
        with patch.object(app,'get_article',return_value=DOCS[0]),patch.object(qa,'answer',return_value='回答') as answer:
            response=self.client.post('/api/ask',json={'ids':[11],'question':'摘要'})
            self.assertEqual(response.status_code,200);self.assertEqual(answer.call_args.args[2],'deepseek')
            self.client.post('/api/ask',json={'ids':[11],'question':'摘要','model':'local'})
            self.assertEqual(answer.call_args.args[2],'local')

    def test_unknown_model_and_evidence_request(self):
        self.assertEqual(self.client.post('/api/ask',json={'ids':[11],'question':'摘要','model':'other'}).status_code,400)
        with patch.object(app,'get_article',return_value=DOCS[0]),patch.object(qa,'evidence_answer',return_value={'answer':'无依据','claims':[],'status':'insufficient'}):
            r=self.client.post('/api/ask',json={'ids':[11],'question':'月球','model':'local','evidence':True})
            self.assertEqual(r.json['status'],'insufficient')
            self.assertIn('本地',r.json['model'])

    def test_deepseek_evidence_allows_eight_but_local_remains_four(self):
        payload={'ids':list(range(1,9)),'question':'养老服务','evidence':True}
        with patch.object(app,'get_article',return_value=DOCS[0]),patch.object(qa,'evidence_answer',return_value={'answer':'资料不足','claims':[],'status':'insufficient'}):
            self.assertEqual(self.client.post('/api/ask',json={**payload,'model':'deepseek'}).status_code,200)
            self.assertEqual(self.client.post('/api/ask',json={**payload,'model':'local'}).status_code,400)

    def test_overview_always_retrieves_first_page_by_relevance(self):
        found={'items':[{'id':i} for i in range(1,11)]}
        with patch.object(app.catalog,'search',return_value=found) as search,patch.object(app,'get_article',return_value=DOCS[0]),patch.object(qa,'select_articles',return_value=[3,1,8]) as select,patch.object(qa,'evidence_answer',return_value={'answer':'回答','claims':[],'status':'ok'}):
            r=self.client.post('/api/overview',json={'question':'养老','mode':'semantic','sort':'time','page':3,'model':'deepseek'})
        self.assertEqual(r.json['source_ids'],[3,1,8])
        self.assertEqual(search.call_args.kwargs['limit'],100)
        self.assertEqual(len(select.call_args.args[1]),10)
        self.assertEqual(search.call_args.args[0]['sort'],'relevance')
        self.assertEqual(search.call_args.args[0]['page'],'1')

    def test_selector_rejects_unknown_ids_and_duplicates(self):
        docs=[{'id':1,'title':'甲','rank_score':0.2},{'id':2,'title':'乙','rank_score':0.1}]
        with patch.object(qa,'generate',return_value='{"ids":[2,2,999,1]}'):
            self.assertEqual(qa.select_articles('问题',docs,'deepseek'),[2,1])
        with patch.object(qa,'generate',return_value='不是JSON'):
            with self.assertRaises(RuntimeError):qa.select_articles('问题',docs,'deepseek')
        with patch.object(qa,'generate',return_value='{"ids":[2,1,1,'):
            self.assertEqual(qa.select_articles('问题',docs,'local'),[2,1])
        with patch.object(qa,'generate',return_value='无关文本 2 1'):
            with self.assertRaises(RuntimeError):qa.select_articles('问题',docs,'local')
        with patch.object(qa,'generate',return_value='{"ids":[2,999]}'):
            with self.assertRaises(RuntimeError):qa.select_articles('问题',docs,'local')

    def test_selector_receives_one_hundred_titles_and_scores_not_bodies(self):
        docs=[{'id':i,'title':f'新闻{i}','rank_score':0.01,'body':'不应发送的正文'} for i in range(100)]
        with patch.object(qa,'generate',return_value=json.dumps({'ids':list(range(10))})) as gen:
            self.assertEqual(qa.select_articles('问题',docs,'deepseek'),list(range(10)))
        prompt=gen.call_args.args[0][1]['content']
        self.assertEqual(len(json.loads(prompt.split('候选标题：',1)[1])),100)
        self.assertNotIn('不应发送的正文',prompt)

    def test_deepseek_receives_selected_full_article(self):
        body='养老服务介绍。'+'正文内容'*1000+'政府还将优化补贴申请流程。'
        doc={'id':11,'title':'养老报道','source':'新闻社','published':'2026-01-01','body':body}
        with patch.object(qa,'generate',return_value='{"claims":[]}') as gen:
            qa.evidence_answer([doc],'养老','deepseek')
        self.assertIn(body,gen.call_args.args[0][1]['content'])

class LifecycleTests(unittest.TestCase):
    def test_rrf_combines_both_rankings_without_treating_scores_as_probabilities(self):
        values=search.fuse_rankings([1,2],[2,3])
        self.assertAlmostEqual(values[1],1/61)
        self.assertAlmostEqual(values[2],1/62+1/61)
        self.assertGreater(values[2],values[1])
    def test_old_or_other_service_is_not_reused(self):
        with patch.object(launch,'compatible',return_value=False),patch.object(launch,'available',side_effect=[False,True]):
            self.assertEqual(launch.choose_port(8765,'new'),(8766,False))

    def test_matching_service_is_reused(self):
        with patch.object(launch,'compatible',return_value=True),patch.object(launch,'available') as free:
            self.assertEqual(launch.choose_port(8765,'same'),(8765,True));free.assert_not_called()

    def test_local_timeout_stops_only_owned_model_and_returns_message(self):
        with patch.object(qa,'ready'),patch.object(qa,'_url','http://127.0.0.1:1'),patch.object(qa,'stop') as stop,patch.object(qa._http,'post',side_effect=requests.exceptions.ReadTimeout):
            with self.assertRaisesRegex(RuntimeError,'超过 110 秒'):qa.generate([],model='local')
            stop.assert_called_once()

    def test_local_evidence_limits_output(self):
        with patch.object(qa,'generate',return_value='{"claims":[]}') as generate:
            qa.evidence_answer(DOCS,'养老服务','local')
            self.assertEqual(generate.call_args.args[2],320)

if __name__=='__main__':unittest.main()
