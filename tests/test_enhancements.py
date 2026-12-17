import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
import shutil
sys.path.insert(0,str(Path(__file__).parent.parent/'src'))
import installer as i
import capacity as c
from gui_strings import LANGUAGES,tr,_TABLE

class Enhancements(unittest.TestCase):
    def test_ipv4(self):
        self.assertEqual(str(i.parse_ipv4('172.22.2.23')),'172.22.2.23/24')
        self.assertEqual(str(i.parse_ipv4('172.22.2.23','255.255.0.0')),'172.22.2.23/16')
        self.assertEqual(str(i.parse_ipv4('172.22.2.23/20','24')),'172.22.2.23/20')
        for addr,mask in [('bad','24'),('172.22.2.23','33'),('172.22.2.23','255.0.255.0')]:
            with self.assertRaises(ValueError): i.parse_ipv4(addr,mask)
    def test_mirrors(self):
        name='openwrt-25.12.6-x86-64-generic-ext4-combined-efi.img.gz'
        item={'name':name,'version':'25.12.6','url':i.BASE+'/releases/25.12.6/targets/x86/64/'+name}
        for source,base in i.SOURCES.items(): self.assertEqual(i.download_url(item,source),base+'/releases/25.12.6/targets/x86/64/'+name)
        self.assertFalse(i.valid_url('https://mirrors.ustc.edu.cn/openwrt/releases/'))
        self.assertTrue(i.valid_url('https://mirrors.ustc.edu.cn/openwrt/releases/',True))
        with self.assertRaises(ValueError): i.download_url(dict(item,url='https://evil.test/'+name),'USTC (China)')
        with self.assertRaises(ValueError): i.download_url(dict(item,url=i.BASE+'/evil/'+name),'Official')
    def test_language_complete(self):
        for key,values in _TABLE.items():
            self.assertEqual(set(values),set(LANGUAGES))
            for language in LANGUAGES: self.assertTrue(tr(language,key))
    def test_disk_inventory_requests_tree(self):
        with patch.object(i,"run",return_value='{"blockdevices":[]}') as run:
            self.assertEqual(i.disk_inventory(),[])
            self.assertIn("--tree",run.call_args.args[0])
    def test_capacity_safety(self):
        for value in ('0','-1','1.5','bad'):
            with self.assertRaises(ValueError): c.requested_size(value)
        self.assertEqual(c.requested_size('128'),128*1024**3)
        with self.assertRaises(ValueError): c.root_geometry({'official':False},128*c.GIB,4)
        with self.assertRaises(ValueError): c.root_geometry({'official':True,'verified':True,'filesystem':'SquashFS'},128*c.GIB,'all')
        with patch.object(i,'eligible_disks') as disks:
            with self.assertRaises(ValueError): i.install_with_capacity({}, {'path':'/dev/sda'},'YES',root_gib=1)
            disks.assert_not_called()

@unittest.skipUnless(all(shutil.which(x) for x in ('sfdisk','mke2fs','resize2fs','e2fsck')), 'requires util-linux and e2fsprogs')
class CapacityIntegration(unittest.TestCase):
    def test_large_disk_plans(self):
        for layout in ('dos','gpt'):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/'source.img'
                with path.open('wb') as f: f.truncate(50*c.MIB)
                c.command(['sfdisk',str(path)],input=f'label: {layout}\nstart=2048,size=4096\nstart=8192,size=65536\n')
                ext=Path(temp)/'root.ext4'
                with ext.open('wb') as f: f.truncate(32*c.MIB)
                c.command(['mke2fs','-q','-t','ext4','-F',str(ext)])
                with ext.open('rb') as src,path.open('r+b') as dst: c.sparse_copy(src,dst,0,32*c.MIB,8192*512)
                prepared={'official':True,'verified':True,'filesystem':'Ext4','path':path,'size':path.stat().st_size}
                old=c.inspect(path,'Ext4')
                for request in ('64','all'):
                    plan=c.make_plan(prepared,128*c.GIB,request,lambda _:None)
                    self.assertLess(sum(len(data) for _,data in plan['metadata']),2*c.MIB)
                    self.assertEqual(plan['start'],old[2]['start'])
                    if request=='64': self.assertEqual(plan['root_bytes'],64*c.GIB)
                    else: self.assertGreater(plan['root_bytes'],127*c.GIB)
                    target=Path(temp)/'target.img'
                    with path.open('rb') as src,target.open('wb') as dst:
                        c.sparse_copy(src,dst); dst.truncate(128*c.GIB)
                    with target.open('r+b') as f: c.apply_plan(f.fileno(),plan,lambda _:None)
                    new=c.inspect(target,'Ext4')
                    self.assertEqual(new[2]['size'],plan['sectors'])
                    self.assertEqual(new[0].get('id'),old[0].get('id'))
                    self.assertEqual(new[2].get('uuid'),old[2].get('uuid'))
                    self.assertLess(target.stat().st_blocks*512,128*c.MIB)
                    target.unlink()
                with self.assertRaises(ValueError): c.make_plan(prepared,128*c.GIB,'128',lambda _:None)
                with self.assertRaises(ValueError): c.root_geometry(dict(prepared,filesystem='SquashFS'),128*c.GIB,'all')
                if layout=='dos':
                    with self.assertRaises(ValueError): c.root_geometry(prepared,3*1024*c.GIB,'all')
