import datetime, tempfile, pathlib, json, server
with tempfile.TemporaryDirectory() as d:
 server.DB=str(pathlib.Path(d)/'fictional.sqlite')
 t=datetime.datetime(2026,12,19,tzinfo=datetime.timezone.utc)
 with server.db() as c:
  assert server.weekly_snapshot(c,t)==('2026-W51',False)
  c.execute('INSERT INTO backup_source VALUES (1,?,0)',(json.dumps({'fictional':1}),))
  assert server.weekly_snapshot(c,t)==('2026-W51',True)
  c.execute('UPDATE backup_source SET payload=?',(json.dumps({'fictional':2}),))
  assert server.weekly_snapshot(c,t)==('2026-W51',False)
 with server.db() as c:
  assert server.weekly_snapshot(c,t+datetime.timedelta(days=7))==('2026-W52',True)
  assert [json.loads(x[0]) for x in c.execute('SELECT payload FROM backups ORDER BY week')]==[{'fictional':1},{'fictional':2}]
 print('PASS 5 assertions: empty source, first week, immutable week, restart/new week, payload integrity')
