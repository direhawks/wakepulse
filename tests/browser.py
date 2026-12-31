from pathlib import Path
from playwright.sync_api import sync_playwright
import shutil

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("google-chrome") or shutil.which("chromium"))
    p = browser.new_page(viewport={"width":550,"height":740})
    p.set_default_timeout(2500)
    p.set_content('<body style="background:#25384d"><homepulse-card></homepulse-card></body>')
    p.add_script_tag(path="custom_components/wakepulse/wakepulse.js")
    p.evaluate("""()=>{
      const host=document.querySelector('homepulse-card')
      const state={alarms:{},revision:0}
      host.hass={language:'en',config:{time_zone:'Europe/Copenhagen'},states:{'media_player.demo':{attributes:{friendly_name:'Bedroom'}}},
        callWS:async msg=>{
          if(msg.type==='media_player/browse_media')return {children:[{can_play:true,title:'Morning light',media_content_id:'library://track/12'}]}
          const d=msg.service_data
          if(d.op==='save')state.alarms[d.id||String(++state.revision)]={...d.item,next:d.item.enabled?1800253800:null}
          if(d.op==='remove')delete state.alarms[d.id]
          return {response:structuredClone(state)}
        }}
      window.show=()=>host.dispatchEvent(new CustomEvent('hp-navigate',{detail:{path:'/wakepulse'},cancelable:true,bubbles:true,composed:true}))
      if(show())throw Error('navigation was not handled')
    }""")
    def click(s):
        p.get_by_text(s,exact=True).first.click()
    for hour in (7,9):
        click('＋ Add alarm')
        p.locator('.wheel').first.evaluate('(n,h)=>n.scrollTop=h*48',hour)
        p.locator('.wheel').last.evaluate('n=>n.scrollTop=30*48')
        click('♫ Choose music')
        click('Morning light')
        click('Save')
    p.locator('#close').click()
    p.wait_for_timeout(120)
    p.evaluate('show()')
    assert p.locator('strong').all_text_contents()==['07:30','09:30']
    click('07:30')
    assert p.locator('.wheel').first.evaluate('n=>n.scrollTop')==336
    assert p.get_by_text('Once',exact=True).get_attribute('aria-pressed')=='true'
    click('Recurring')
    for s in ['Sa','Su']:
        click(s)
    p.locator('.fade input, input[type=checkbox]').last.click()
    p.mouse.move(0,0)
    p.wait_for_timeout(150)
    p.screenshot(path='wakepulse.png')
    click('Save')
    click('07:30')
    assert p.get_by_text('Recurring',exact=True).get_attribute('aria-pressed')=='true'
    assert p.get_by_text('Sa',exact=True).get_attribute('aria-pressed')=='false'
    click('‹ Alarms')
    p.locator('.alarm input').first.click()
    p.get_by_text('Saved · Off').wait_for()
    click('09:30')
    p.once('dialog',lambda dialog:dialog.accept())
    click('Delete')
    assert p.locator('strong').count()==1
    browser.close()
