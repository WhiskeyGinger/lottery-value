import datetime as dt, json, os, unittest, urllib.error
from pathlib import Path
import cardkit, value as V

NOW=dt.datetime(2026,11,28,14,13,tzinfo=dt.timezone.utc); TONIGHT=dt.datetime(2026,11,29,3,59,tzinfo=dt.timezone.utc)

def fake_render(page, name='card.png', height=cardkit.H):
    p=Path('/tmp',name); p.write_bytes(b'\x89PNG'+b'0'*2000); return str(p)

class Card(unittest.TestCase):
    def test_content(self):
        r=V.ticket_value('powerball',850e6,400e6,0); h=V.card_html(r,TONIGHT)
        for s in ('LOTTERY','$850M','Powerball jackpot','Cash option $400M','TICKET WORTH $%.2f'%r['value'],'PRICE $2','back %d%%'%round(100*r['value']/2),
                  '1 IN 292,201,338','Sat Nov 28 · 9:59 PM CST','Not betting advice'): self.assertIn(s,h)
        self.assertNotIn('🔴',h)                                          # no emoji in the picture

    def test_good_ticket_shows_plus(self):
        r=V.ticket_value('powerball',9e9,4.5e9,0); self.assertIn('+$%.2f'%(r['value']-2),V.card_html(r,TONIGHT))

    def test_escaping(self):
        self.assertEqual(cardkit.esc('<b>&'),'&lt;b&gt;&amp;')

    def test_off_by_default(self):
        os.environ.pop('DISCORD_PICK_IMAGES',None); self.assertNotIn('_cards',V.message([(V.ticket_value('powerball',850e6,400e6),TONIGHT)]))

class Send(unittest.TestCase):
    def setUp(self):
        os.environ['DISCORD_PICK_IMAGES']='on'; self.reqs=[]; self.orig=cardkit.render
    def tearDown(self): os.environ.pop('DISCORD_PICK_IMAGES',None); cardkit.render=self.orig
    def opener(self, fail_multipart=False):
        t=self
        class R:
            status=200
            def __enter__(s): return s
            def __exit__(s,*a): return False
        def op(req,timeout):
            t.reqs.append(req)
            if fail_multipart and req.headers['Content-type'].startswith('multipart'): raise urllib.error.HTTPError(req.full_url,413,'big',{},None)
            return R()
        return op
    def msg(self): return V.message([(V.ticket_value('powerball',850e6,400e6),TONIGHT),(V.ticket_value('megamillions',1.5e9,690e6),TONIGHT)])

    def test_cards_attached(self):
        cardkit.render=fake_render
        self.assertTrue(V.deliver('https://d/api/webhooks/1/t',self.msg(),opener=self.opener(),sleep=lambda s:None))
        q=self.reqs[0]; self.assertTrue(q.headers['Content-type'].startswith('multipart/form-data'))
        self.assertIn(b'filename="powerball.png"',q.data); self.assertIn(b'filename="megamillions.png"',q.data)
        self.assertIn(b'attachment://powerball.png',q.data); self.assertNotIn(b'_cards',q.data)

    def test_render_failure_sends_text(self):
        cardkit.render=lambda *a,**k: None
        self.assertTrue(V.deliver('https://d/x',self.msg(),opener=self.opener(),sleep=lambda s:None))
        self.assertEqual(self.reqs[-1].headers['Content-type'],'application/json'); self.assertNotIn('_cards',json.loads(self.reqs[-1].data))

    def test_upload_refused_sends_text(self):
        cardkit.render=fake_render
        self.assertTrue(V.deliver('https://d/x',self.msg(),opener=self.opener(fail_multipart=True),attempts=1,sleep=lambda s:None))
        self.assertEqual(self.reqs[-1].headers['Content-type'],'application/json')

    def test_sample_cards_are_labelled(self):
        self.assertTrue(all('SAMPLE' in p for _,p,_ in V.sample(NOW)['_cards']))

    @unittest.skipUnless(cardkit.chrome(),'needs Chrome (present on GitHub runners)')
    def test_real_render(self):
        p=cardkit.render(V.card_html(V.ticket_value('powerball',850e6,400e6),TONIGHT),'pb.png',V.CARD_H)
        self.assertEqual(Path(p).read_bytes()[:4],b'\x89PNG')

if __name__=='__main__': unittest.main()
