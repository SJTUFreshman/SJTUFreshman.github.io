"""Rebuild the two Taiwan entries in a continuous projection and archive their DEM inputs."""
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]


def main():
    fitter=runpy.run_path(str(ROOT/'scripts/build-complete-region-geography.py'))
    regional=fitter['regional']
    sample=regional.dem
    archive=[]
    def capture(*args):
        terrain=sample(*args)
        archive.append(sample.__globals__['CURRENT_ARCHIVE'])
        return terrain
    regional.dem=capture
    members=regional.taiwan_units()
    for ident,mode in [('CHN:taiwan','cultural'),('710000','overview')]:
        spec={'id':ident,'mode':mode,'members':members}
        dest=regional.OUT/(regional.slug(spec)+'.json')
        previous=regional.read(dest)
        archive.clear()
        doc=regional.build({**spec,'title':previous['title'],'visited':previous['visited']})
        assert len(archive)==2
        doc['terrain_provenance']={'source_archives':archive[:],'dem_source':'https://registry.opendata.aws/terrain-tiles/',
            'geometry_source':'tools/relief-atlas/regions/taiwan-nlsc.zip'}
        regional.write(dest,doc)


if __name__=='__main__':main()
