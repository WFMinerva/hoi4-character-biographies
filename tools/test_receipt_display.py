"""Regression cases for the display-only changes, with no writes."""
import unittest
import io
import zipfile
import receipt_display as d

class Display(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files,cls.manifest=d.render()
        cls.changes=[d.decode(v) for v in cls.files['display.jsonl'].splitlines()]
        cls.table=d.p.index([d.decode(v)for v in cls.files['keys.jsonl'].splitlines()],'key')

    def test_english_digest_and_scope(self):
        file=d.p.BASE+'/'+d.p.BODY_PATH
        self.assertEqual(self.manifest['files'][file],'06abb13f6e25be0901621b52fe019b8d1453dd4b8474e1ae9eb76eb963000b1c')
        direct={v['key'] for v in self.changes if v['language']=='en' and v['key']==v['terminal']}
        self.assertEqual(len(direct),22)
        self.assertEqual(sum(self.table[k]['id']==2822 for k in direct),2)

    def test_preserve_accents(self):
        text='Șova ș ț ạảấầậếễố Đình Čř João Áé Š Ý'
        mapped='Şova ş ţ aaâââêêô Đình Čř João Áé Š Ý'
        self.assertEqual(d.display('en',dict(id=2931),text),mapped)
        self.assertEqual(d.display('zh',dict(key='check'),'KSČ Přikryl Ě Ngô'),'KSC Prikryl Ě Ngô')

    def test_no_unrelated_shimomura_deletion(self):
        r=self.table['CBIO_JAP_osamu_shimomura_desc']
        self.assertEqual(d.display('en',r,d.JA),d.JA_DISPLAY)
        for bad in (d.JA_DISPLAY,d.JA+d.JA,d.JA.replace('economist','scientist')):
            with self.assertRaises(ValueError):
                d.display('en',r,bad)
        self.assertEqual(d.display('zh',r,'下村治'),'下村治')

    def test_m020(self):
        r=self.table[d.M020]
        self.assertEqual(r['id'],3325)
        self.assertIn('M020',r['cases'])
        for v in ('蒙古语：Oлзийтийн Бадрах','蒙古语：Олзийтийн Бадрах','巴德拉克'):
            with self.assertRaises(ValueError):
                d.display('zh',r,v)

    def test_each_alias_has_a_direct_receipt(self):
        changed={(v['language'],v['key']):v for v in self.changes}
        self.assertEqual(len(changed),len(self.changes))
        for (lang,k),row in changed.items():
            t=row['terminal']
            self.assertEqual(row['source_sha'],self.table[k][lang+'_source_sha'])
            self.assertEqual(row['display_sha'],self.table[k][lang+'_sha'])
            self.assertNotEqual(row['source_sha'],row['display_sha'])
            self.assertEqual(row['display_sha'],changed[lang,t]['display_sha'])
            self.assertEqual('display'in row,k==t)
            self.assertTrue(self.table[k]['active'])
        self.assertEqual(sum(k!=v['terminal']for (_,k),v in changed.items()),17)

    def test_inventory(self):
        with zipfile.ZipFile(io.BytesIO(self.files[d.ARCHIVE])) as z:
            self.assertEqual(z.testzip(),None)
            self.assertEqual(set(z.namelist()),set(self.manifest['files']))
            self.assertEqual(z.read(d.p.BASE+'.mod'),z.read(d.p.BASE+'/descriptor.mod'))
        self.assertEqual(self.manifest['counts']['active'],7550)
        self.assertEqual(self.manifest['counts']['assignments'],1743)
        self.assertFalse(self.manifest['release_approved'])

if __name__=='__main__':
    unittest.main()
