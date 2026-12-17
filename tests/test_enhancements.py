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
    def test_capacity_safety(self):
        for value in ('0','17','1.5','bad'):
            with self.assertRaises(ValueError): c.requested_size(value)
        self.assertEqual(c.requested_size('4'),4*1024**3)
        with self.assertRaises(ValueError): c.expanded_size({'official':False},4)
        with patch.object(i,'eligible_disks') as disks:
            with self.assertRaises(ValueError): i.install_with_capacity({}, {'path':'/dev/sda'},'YES',root_gib=1)
            disks.assert_not_called()

@unittest.skipUnless(all(shutil.which(x) for x in ('sfdisk','mke2fs','resize2fs','e2fsck')), 'requires util-linux and e2fsprogs')
class CapacityIntegration(unittest.TestCase):
    def test_gpt_mbr_and_ext4(self):
        for layout,fs in [('dos','SquashFS'),('gpt','SquashFS'),('dos','Ext4'),('gpt','Ext4')]:
            with self.subTest(layout=layout,fs=fs), tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/'source.img'
                with path.open('wb') as f: f.truncate(50*c.MIB)
                c.command(['sfdisk',str(path)],input=f'label: {layout}\nstart=2048,size=4096\nstart=8192,size=65536\n')
                if fs=='SquashFS':
                    with path.open('r+b') as f: f.seek(8192*512); f.write(b'hsqs')
                else:
                    ext=Path(temp)/'root.ext4'
                    with ext.open('wb') as f: f.truncate(32*c.MIB)
                    c.command(['mke2fs','-q','-t','ext4','-F',str(ext)])
                    with ext.open('rb') as src,path.open('r+b') as dst: c.sparse_copy(src,dst,0,32*c.MIB,8192*512)
                prepared={'official':True,'verified':True,'filesystem':fs,'path':path,'size':path.stat().st_size}
                result=c.expand(prepared,1,lambda _:None)
                _,_,root=c.inspect(result['path'],fs)
                self.assertEqual(root['size'],c.GIB//512)
                self.assertEqual(path.stat().st_size,50*c.MIB)
                if fs=='Ext4':
                    with result['path'].open('rb') as f:
                        f.seek(root['start']*512+1024); sb=f.read(1024)
                    import struct
                    blocks=struct.unpack_from('<I',sb,4)[0]; scale=struct.unpack_from('<I',sb,24)[0]
                    self.assertEqual(blocks*(1024<<scale),c.GIB)
                i.cleanup(result)
