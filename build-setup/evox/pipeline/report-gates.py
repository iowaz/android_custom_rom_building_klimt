#!/usr/bin/env python3
"""Strict historical comparison identities; no count threshold or FAIL waiver."""
import json,re
from pathlib import Path
import paths
import kernel_contract
B=Path(__file__).resolve().parent
HISTORICAL_SPL_LABELS = {
    'system SPL 2026-10-05': 'system SPL matches the selected build reference',
    'every ro.build.version.security_patch is 2026-10-05':
        'every ro.build.version.security_patch matches the selected build reference',
}
def validate(report,build,kernel_expectation=None):
    # evoxNN up to evox31, YYYYMMDD[.N] from 2026-11-04 (every date build takes the newest profile).
    if not paths.is_build(build):raise ValueError('Invalid build profile')
    text=(report/'raw-musthold.txt').read_text()
    extracted=(report/'raw-extract.txt').read_text()
    if any(x in extracted for x in ['extract failed','Traceback','Unsupported filesystem']):
        raise ValueError('Extraction tool failure')
    for p in ['system','system_ext','product','vendor','odm','vendor_dlkm','system_dlkm','odm_dlkm']:
        if f'evox {p}:' not in extracted:raise ValueError('Missing filesystem: '+p)
    required=['exit=0',
        'fastboot-info.txt == author','fastboot-info.txt == b9','android-info.txt == author','android-info.txt == b9',
        'vendor_boot dtb IDENTICAL to live slot b','modules 888;',
        'CRC MISMATCHES vs kernel 0; UNRESOLVED 1','  unresolved mtk_drm_gateic_set_backlight']
    # super_empty: byte-identical to both references; from evox27 on, the same layout with every logical
    # partition readonly (Evolution X build/make 90d0063) is accepted too (musthold.sh M3 checks both).
    for ref in ('author','build9'):
        accepted=[f'super_empty: IDENTICAL to {ref}']
        if paths.at_least(build,27):
            accepted.append(f'super_empty: SAME LAYOUT as {ref}, every partition readonly (build/make 90d0063)')
        if not any(line in text.splitlines() for line in accepted):
            raise ValueError('Must-hold missing: super_empty vs '+ref)
    if paths.at_least(build,26):
        # The kernel release ends in -ab<build> (evox26: ab26, evox27: ab27, 20261105: ab20261105).
        kernel=re.findall(r'^Linux version .*$',text,re.M)
        if len(kernel)!=1:
            raise ValueError('Kernel identity differs from the selected build reference')
        kernel_contract.validate_banner(kernel[0],build,kernel_expectation)
    else:
        required.append('Linux version 6.6.142-android15-8 (android-build@')
    for value in required:
        if value not in text:raise ValueError('Must-hold missing: '+value)
    if any(x in text for x in ['DIFFERS','Traceback','No such file','  MISMATCH']):
        raise ValueError('Must-hold failure/tool error')
    payloads=re.findall(r'^([0-9a-f]{64}) payload=.*dtbo[^\n]*$',text,re.M)
    if len(payloads)!=3 or len(set(payloads))!=1:raise ValueError('DTBO payload disagreement/missing')
    fix=(report/'raw-fixcheck.txt').read_text()
    if 'Traceback' in fix:raise ValueError('Patch checker execution error')
    records=[]
    for line in fix.splitlines():
        if line.startswith(('OK   ','FAIL ')):
            name = re.sub(r'\([0-9a-f]{16}\)', '(certificate)', line[5:].strip())
            records.append((HISTORICAL_SPL_LABELS.get(name, name), line.startswith('OK   ')))
    names=[name for name,passed in records]
    expected=json.loads((B/'expected-legacy-checks.json').read_text())
    if len(set(names))!=len(names):raise ValueError('Duplicate patch check identity')
    if set(names)!=set(expected):raise ValueError('Coverage identity mismatch: missing='+str(sorted(set(expected)-set(names)))+' extra='+str(sorted(set(names)-set(expected))))
    failed=[name for name,passed in records if not passed]
    if failed:raise ValueError('Patch packaging failures: '+str(failed))
    return {'musthold':'pass','profile':build,'checks':[{'name':n,'pass':p} for n,p in records],
            'historical_module_count':888,'unresolved_symbol':'mtk_drm_gateic_set_backlight'}
if __name__=='__main__':
    import sys
    print(json.dumps(validate(Path(sys.argv[1]),paths.current_build()),indent=2))
