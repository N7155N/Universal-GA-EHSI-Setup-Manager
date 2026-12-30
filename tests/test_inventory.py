import json, tempfile, sqlite3, unittest, hashlib, os
from pathlib import Path
from unittest.mock import patch
from setup_manager.inventory import *
from setup_manager.report import write_report

class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.drive=self.root/"drive";self.drive.mkdir();self.local=self.root/"local";self.local.mkdir()
    def touch(self,p,data=b""):
        p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data);return p
    def db(self,name,sql):
        p=self.root/name
        with sqlite3.connect(p) as db:db.executescript(sql)
        return p
    def snapshot(self):
        return {str(p.relative_to(self.root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.rglob("*") if p.is_file()}
    def test_multiple_roots_and_dedup(self):
        a=self.drive/"X-Plane 12 LAB";b=self.drive/"Games"/"X-Plane 12"
        self.touch(a/"X-Plane.exe");self.touch(b/"X-Plane.exe")
        self.assertEqual(set(discover_xplane([a,a], [self.drive],self.local)),{a,b})
    def test_install_list_and_steam_vdf(self):
        a=self.root/"custom root";b=self.root/"Library"/"steamapps"/"common"/"X-Plane 12"
        self.touch(a/"X-Plane.exe");self.touch(b/"X-Plane.exe")
        self.touch(self.local/"x-plane_install_12.txt",str(a).encode())
        self.touch(self.drive/"Steam"/"steamapps"/"libraryfolders.vdf",f'"libraryfolders" {{ "1" {{ "path" "{self.root/"Library"}" }} }}'.encode())
        self.assertEqual(set(discover_xplane([], [self.drive], self.local)),{a,b})
    def test_native_never_inspects_external(self):
        p=self.root/"broken.sqlite";p.write_text("not a DB")
        with patch("setup_manager.inventory.db_inspect",side_effect=AssertionError("external read")):
            report=scan("native",overrides={"openaip":str(p)},roots=[self.drive],local=self.local)
        self.assertTrue(all(r["status"]=="EXCLUDED" for r in report["rows"] if r["group"]=="Reference database"))
    def test_mode_preference_not_changed(self):
        p=self.touch(self.local/"UniversalGAEHSI_v073"/"data_mode.json",b'{"schema":1,"mode":"hybrid","native_radio_authorized":false}')
        before=self.snapshot();report=scan("native",roots=[self.drive],local=self.local)
        self.assertEqual(report["existing_mode"],"hybrid");self.assertEqual(report["preview_mode"],"native");self.assertEqual(before,self.snapshot())
    def test_bridge_duplicate_presence(self):
        a=self.drive/"X-Plane 12";self.touch(a/"X-Plane.exe")
        scripts=a/"Resources/plugins/FlyWithLua/Scripts"
        self.touch(scripts/BRIDGE);self.touch(scripts/"TelemetryBridge_other.lua")
        rows=simulator_rows(a)
        self.assertTrue(any(r.name=="Potential bridge duplicates" and r.status=="REVIEW" for r in rows))
    def test_manifest_hash_mismatch(self):
        base=self.root/"ehsi";src=self.touch(base/"Universal_GA_EHSI_v0.8.0_External.py",b"abc")
        m=self.touch(base/"Universal_GA_EHSI_Manifest_v0.8.0.json",json.dumps({"version":"0.8.0","base_version":"0.7.9","files":{src.name:{"sha256":hashlib.sha256(b"abc").hexdigest()}}}).encode())
        self.assertEqual(manifest_row(m).status,"PRESENT");src.write_bytes(b"tampered");self.assertEqual(manifest_row(m).status,"REVIEW")
        self.assertEqual(discover_ehsi([base],[],self.local),[m])
    def test_openaip_counts_read_only(self):
        p=self.db("a ?#.sqlite","CREATE TABLE features(country,category,id,name,geometry,fetched); CREATE TABLE metadata(key,value); INSERT INTO features VALUES('GB','airspaces',1,'A','{}','2026-12-01'),('DE','reporting-points',2,'B','{}','2026-12-02');")
        before=self.snapshot();r=db_inspect("openaip",p)
        self.assertEqual(r.status,"SCHEMA OK");self.assertEqual(r.evidence["countries"],2);self.assertEqual(r.evidence["counts"]["airspaces"],1);self.assertEqual(before,self.snapshot())
    def test_wrong_schema_corruption_and_wal(self):
        p=self.db("empty.sqlite","CREATE TABLE unrelated(id);")
        self.assertEqual(db_inspect("openaip",p).status,"REVIEW")
        p.write_text("garbage");self.assertEqual(db_inspect("openaip",p).status,"UNVERIFIED")
        self.touch(Path(str(p)+"-wal"),b"active");self.assertIn("WAL",db_inspect("openaip",p).detail)
    def test_gpkg_and_geodata(self):
        p=self.db("a.gpkg","CREATE TABLE gpkg_geometry_columns(table_name,column_name,srs_id); CREATE TABLE gpkg_contents(table_name,data_type); INSERT INTO gpkg_geometry_columns VALUES('land','geom',4326);")
        self.assertEqual(db_inspect("gpkg",p).status,"SCHEMA OK")
        q=self.db("geo.sqlite","CREATE TABLE features(id,wkb,layer,scale,name,kind,properties); CREATE TABLE feature_rtree(id,minx,maxx,miny,maxy); CREATE TABLE metadata(key,value); CREATE TABLE datasets(dataset); INSERT INTO metadata VALUES('schema_version','1'),('crs','EPSG:4326'); INSERT INTO features VALUES(1,'x','land',10,'','','{}');")
        self.assertEqual(db_inspect("geodata",q).evidence["counts"],{"land / 10":1})
    def test_sonny_reference_paths_and_pyramids(self):
        p=self.db("terrain.sqlite","CREATE TABLE tiles(id,path,west,north); CREATE TABLE bounds(id,west,east,south,north); CREATE TABLE metadata(key,value); INSERT INTO tiles VALUES(1,'Tiles/a.tif',0,51),(2,'../escape.tif',1,51); INSERT INTO bounds VALUES(1,0,1,50,51),(2,1,2,50,51);")
        self.touch(p.parent/"Tiles/a.tif")
        r=db_inspect("terrain",p);self.assertEqual(r.status,"REVIEW");self.assertEqual(r.evidence["missing_pyramids"],4);self.assertEqual(r.evidence["unsafe_paths"],1);self.assertEqual(r.evidence["extent_wsen"],(0,50,2,51))
    def test_full_hybrid_scan_no_writes(self):
        p=self.db("data.sqlite","CREATE TABLE features(country,category,id,name,geometry,fetched); CREATE TABLE metadata(key,value); INSERT INTO features VALUES('GB','airspaces',1,'A','{}','2026-12-01');")
        before=self.snapshot();result=scan("hybrid",overrides={"openaip":p},roots=[self.drive],local=self.local)
        self.assertEqual(before,self.snapshot());self.assertTrue(any(r["name"]=="OpenAIP" and r["status"]=="SCHEMA OK" for r in result["rows"]))
    def test_export_no_overwrite_csv_sanitized(self):
        report=scan(roots=[],local=self.local);report["rows"][0]["detail"]="=1+1"
        p=self.root/"out.csv";write_report(p,report);self.assertIn("'=1+1",p.read_text(encoding="utf-8-sig"))
        with self.assertRaises(FileExistsError):write_report(p,report)
        q=self.root/"out.json";write_report(q,report);self.assertTrue(json.loads(q.read_text())["read_only"])

if __name__=="__main__":unittest.main()
