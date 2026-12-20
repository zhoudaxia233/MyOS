import json

import pytest

from myos.personal.cli import main
from myos.personal.store import Store
from tests.test_personal_store import AUTH, asset


def test_export_is_an_explicit_snapshot_without_evidence(tmp_path, capsys):
    store = Store(tmp_path / 'data')
    cli = ['--data', str(store.root), 'export']
    chosen = asset(examples=[{'text': 'private quote', 'source': 'owner-message:1'}])
    chosen.update(status='adopted', id='selected-id', content='Old wording')
    store.put(chosen, expected_revision=0, authorization=AUTH)
    chosen['content'] = 'Use short paragraphs. 中文'
    store.put(chosen, expected_revision=1, authorization=AUTH)
    store.put(dict(chosen, id='other', core=True, title='Unselected', content='Other content'), expected_revision=0, authorization=AUTH)
    store.put(asset(), expected_revision=0, authorization=AUTH)
    main(cli)
    assert json.loads(capsys.readouterr().out) == [{'id': 'other', 'title': 'Unselected'}, {'id': 'selected-id', 'title': chosen['title']}]
    args = [*cli, '--only', 'selected-id']
    main(args)
    preview = capsys.readouterr().out
    for value in (chosen['content'], chosen['title'], chosen['applicability'], chosen['boundaries'][0], '(principle)'):
        assert value in preview
    for value in ('private quote', 'Old wording', 'Unselected', 'Other content', 'selected-id', chosen['basis'], 'owner-message', AUTH['request']):
        assert value not in preview
    path = tmp_path / 'copy.md'
    main([*args, '--out', str(path)])
    assert path.read_text() == preview and path.stat().st_mode & 0o777 == 0o600
    store.put(dict(chosen, status='inactive'), expected_revision=2, authorization=AUTH)
    with pytest.raises(SystemExit):
        main(args)
    assert path.read_text() == preview


def test_export_fails_closed_before_writing(tmp_path, capsys):
    store = Store(tmp_path / 'data')
    store.put(dict(asset(), status='adopted'), expected_revision=0, authorization=AUTH)
    store.put(dict(asset(), id='pending'), expected_revision=0, authorization=AUTH)
    cli = ['--data', str(store.root), 'export']
    path = tmp_path / 'copy.md'
    link = tmp_path / 'link.md'
    link.symlink_to(path)
    for args, dest in [([], path), (['--only', 'model', 'pending'], path), (['--only', 'missing'], path),
                       (['--only', 'model'], store.root / 'copy.md'), (['--only', 'model'], link)]:
        with pytest.raises(SystemExit) as exc:
            main([*cli, *args, '--out', str(dest)])
        assert exc.value.code == 2 and not dest.exists() and not capsys.readouterr().out
    path.write_text('keep')
    with pytest.raises(SystemExit):
        main([*cli, '--only', 'model', '--out', str(path)])
    assert path.read_text() == 'keep'
