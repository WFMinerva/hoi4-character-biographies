"""Offline regression tests. Never edit the inputs or any candidate."""
import unittest
from unittest.mock import patch
import receipt_pack as p

class ReceiptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.version=list(p.VERSIONS)[-1]
        cls.preflight=not cls.version.startswith('rc')
        _,cls.routes,cls.views,cls.names,_=p.materialize(cls.version)
        _,cls.orig,cls.words,cls.targets=p.base_files()
        zh,en=p.values(cls.routes,cls.views,cls.words,cls.preflight)
        cls.out=p.render_books(cls.orig,zh,en,cls.routes,cls.names)
        cls.books=p.extract(cls.out)

    def validate(self,delta):
        return p.validate(self.out|delta,self.orig,self.routes,self.views,self.names,self.targets,self.preflight)

    def test_expected_coverage(self):
        self.assertEqual(len(self.validate({})),1522)
        self.assertEqual(len(self.routes),7608)
        live=set(self.views)
        self.assertEqual(len(live),7550)
        self.assertEqual(len({self.routes[k]['id'] for k in live}),3728)
        self.assertEqual(sum(r['operation']=='暂停挂接' for r in self.routes.values()),47)
        self.assertEqual(sum(r['operation']=='撤下' for r in self.routes.values()),11)
        for k in self.routes.keys()-live:
            self.assertNotIn(k,self.books['zh'])
            self.assertNotIn(k,self.books['en'])
        self.assertNotIn(p.EMPTY,self.out)
        self.assertEqual(self.targets-live,p.OMIT.keys())
        self.assertEqual(self.orig[p.SEVEN],self.out[p.SEVEN])
        self.assertEqual(self.orig[p.RULE],self.out[p.RULE])

    def test_approved_links(self):
        links=p.rows(p.SRC/'links.jsonl')
        self.assertEqual({v['id'] for v in links},{11,514,1210,1370,1547,1784,2376})
        for v in links:
            k,t=v['path']
            self.assertNotEqual(v['w_sha'],v['final_sha'])
            for lang in p.LANG:
                self.assertEqual(self.books[lang][k],'$'+t+'$')
                self.assertEqual(self.views[k][lang],self.views[t][lang])
        two={k:t for k,r in self.routes.items() if (t:=r['emitted_target']) and self.routes[t]['emitted_target']}
        self.assertEqual(len(two),6)
        for k,t in two.items():
            for lang in p.LANG:
                self.assertEqual(self.books[lang][k],'$'+t+'$')

    def test_wrong_link_even_if_same_text(self):
        k,t=next((k,t) for k,r in self.routes.items() if (t:=r['emitted_target']) and self.routes[t]['emitted_target'])
        self.assertEqual(self.views[k],self.views[t])
        a=('$'+t+'$').encode()
        b=('$'+self.routes[t]['emitted_target']+'$').encode()
        data=self.out[p.BODY_PATH]
        self.assertIn(a,data)
        with self.assertRaises(ValueError):
            self.validate({p.BODY_PATH:data.replace(a,b,1)})

    def test_cycle(self):
        k,t=next((k,t) for k,r in self.routes.items() if (t:=r['emitted_target']) and t!=k)
        with patch.dict(self.routes[t],emitted_target=k),self.assertRaises(ValueError):
            self.validate({})

    def test_bom_header_and_duplicate(self):
        raw=self.out[p.BODY_PATH]
        for invalid in (raw[3:],raw.replace(b'l_english:',b'l_simp_chinese:',1),raw+raw.splitlines(True)[1]):
            with self.subTest(case=len(invalid)),self.assertRaises(ValueError):
                p.extract({p.BODY_PATH:invalid})

    def test_script_drift_and_stale_target(self):
        for delta in ({p.MAIN:self.orig[p.MAIN]},{p.MAIN:self.out[p.MAIN]+b'\n'},
                      {p.RULE:self.out[p.RULE]+b' '},{p.SEVEN:self.out[p.SEVEN]+b' '}):
            with self.subTest(path=next(iter(delta))),self.assertRaises(ValueError):
                self.validate(delta)

    def test_titles_and_names(self):
        self.assertEqual(self.books['en'][p.NAME],'Álvaro Fiúza de Castro')
        self.assertEqual(self.books['zh'][p.IRE],'埃翁·奥达菲')
        self.assertEqual(self.books['zh'][p.BUL].split(p.BREAK)[0],'阿塔纳斯·帕夫洛夫·日尔科夫')
        for k,title in p.PREFIXES.items():
            self.assertEqual(self.books['en'][k].split(p.BREAK)[0],title)
        bad=self.out[p.MIXED_PATH].replace(b'Atanas Pavlov',b'Atanas')
        with self.assertRaises(ValueError):
            self.validate({p.MIXED_PATH:bad})

    def test_exceptions_stay_scoped(self):
        get=lambda i:next(self.views[k] for k,r in self.routes.items() if r['id']==i and k in self.views)
        for i in (2601,3326,1504,3711):
            v=get(i)
            p.encode_body(i,v['zh'],v['en'],False)
        for i in (2601,3326,1504):
            v=get(i)
            with self.assertRaises(ValueError):
                p.encode_body(1,v['zh'],v['en'],False)
        v=get(3711)
        with self.assertRaises(ValueError):
            p.encode_body(3711,v['zh']+'建议人工复查。',v['en'],False)
        row=next(r for r in p.rows(p.SRC/'entries.jsonl') if r['ref']=='old/2225')
        with self.assertRaises(ValueError):
            p.encode_body(2225,row['zh'],row['en'],False)
        if not self.preflight:
            self.assertNotIn('$',get(2225)['en'])

    def test_supplements(self):
        for x in p.rows(p.SRC/'supplements.jsonl'):
            k=x['key']
            self.assertEqual(k,p.PAIRS[x['id']])
            self.assertEqual(p.h(self.views[k][x['language']]),x['after_sha256'])

    def test_only_two_sentences(self):
        original=self.orig[p.UI]
        new=p.ui_edit(original)
        self.assertEqual(new.count(p.UI_NEW.encode()),2)
        self.assertEqual([i for i,(a,b) in enumerate(zip(original.splitlines(),new.splitlines(),strict=True),1)
                          if a!=b],[3,9])
        self.assertEqual(new.replace(p.UI_NEW.encode(),p.UI_OLD.encode()),original)
        with self.assertRaises(ValueError):
            p.ui_edit(new)
        with self.assertRaises(ValueError):
            p.ui_edit(original+b' ')

    def test_no_blind_vanilla_pass(self):
        with patch.object(p,'find_vanilla_reference',return_value=None),self.assertRaises(ValueError):
            p.emit(self.version,verify=True,vanilla=True)

if __name__=='__main__':
    unittest.main()
