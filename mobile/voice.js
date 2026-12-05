export function useVoice(webRef) {
  return async function handleVoice(msg) {
    if (msg.action === 'cancel-voice') return;
    webRef.current?.injectJavaScript(
      'window.dispatchEvent(new CustomEvent("macromate-voice",{detail:{error:"Gunakan mikrofon browser atau keyboard suara perangkat Anda."}}));true;'
    );
  };
}
