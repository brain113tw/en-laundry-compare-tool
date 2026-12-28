// Every word on the page, in every language. To add a language, copy one block, translate the right-hand side, and send a pull request.
// {curly} parts are filled in by the page; keep them.

export const LANGUAGES = { en: 'English', 'zh-Hant': '繁體中文', ja: '日本語' };

export const WORDS = {
  en: {
    title: 'Before/After Studio',
    hello: 'Go on, scrub the bear.', hello2: 'Go on, scrub the patio.',
    pitch: 'Then do it with your own two photos. You get a video, a GIF or a slider for your website. Nothing is uploaded.', pitchShort: 'Then use your own photos. Nothing is uploaded.',
    photos: 'Your two photos', before: 'Before', after: 'After', choose: 'Choose a photo', chooseHint: 'or drop it here', replace: 'Replace the {which} photo', swap: 'Swap', orTry: 'Samples', bear: 'Bear', patio: 'Patio', rendered: 'The samples are 3D renderings, not real cleaning results.',
    lineup: 'Line up the photos', auto: 'Automatically', working: 'Comparing the two photos…',
    turned: 'turned {a}°', larger: 'enlarged {z}%', smaller: 'reduced {z}%', moved: 'shifted a little', tilted: 'brought to the same viewpoint', matched: 'Lined up. The Before photo was {what}.', fits: 'They already lined up.', matchedBy: '{n} points match.',
    different: 'These two look too different to be sure, so nothing was moved.', plain: 'There is too little detail in the photos to go by, so nothing was moved.', manual: 'Lined up by hand.', off: 'Off. The photos are shown as they were taken.',
    byHand: 'Adjust by hand', handHint: 'Drag the Before photo over the After photo. Scroll or pinch to resize.', turnLeft: 'Turn left', turnRight: 'Turn right', bigger: 'Larger', tinier: 'Smaller', done: 'Done', reset: 'Start over',
    reveal: 'How it changes', foam: 'Foam', scrub: 'Scrub', wipe: 'Wipe', iris: 'Circle', fade: 'Fade', speed: 'Speed', slow: 'Slow', normal: 'Normal', fast: 'Fast',
    shape: 'Shape', story: 'Reel, story', post: 'Post', square: 'Square', wide: 'Wide', photo: 'As taken', frame: 'Move the crop', frameHint: 'Drag to choose what is shown. Scroll or pinch to zoom.',
    wordsTitle: 'Words on the picture', label1: 'First label', label2: 'Second label', by: 'Your name', byHint: '@yourshop', none: 'Leave empty for none',
    save: 'Save as', video: 'Video', gif: 'GIF', page: 'Web slider', picture: 'Picture', videoFor: 'Reels, TikTok, Shorts', videoNot: 'Not in this browser', gifFor: 'Chats, email, README', pageFor: 'Your own website', pictureFor: 'Posts, print',
    saveVideo: 'Save video', saveGif: 'Save GIF', savePage: 'Save web slider', savePicture: 'Save picture', making: 'Working… {n}%', stop: 'Stop', stopped: 'Stopped. Nothing was saved.', saved: 'Saved {name} ({size}).', share: 'Share', copyCode: 'Copy the embed code', copied: 'Copied.',
    star: 'Did this save you some work? A star helps other people find it.', starIt: 'Star it on GitHub', starShort: 'Star',
    safeTitle: 'Your photos stay on this device.', safe: 'This page is not allowed to send anything anywhere. Its first lines contain the rule connect-src ‘none’, and your browser enforces it. Open the network tab and see for yourself.',
    honest: 'Photos are moved and cropped, never brightened or retouched.', editor: 'Batches, privacy masks and project files are in the full editor (in Chinese).',
    play: 'Play', pause: 'Pause', scrubIt: 'Scrub it yourself', again: 'Scrub again', scrubHint: 'Scrub with your mouse or finger', settings: 'Settings', toPicture: 'Back to the picture', clean: 'Spotless! Save your scrub as a video.', cleanOwn: 'Spotless! That scrub is now your video.', mine: 'Use my photos', other: 'Add the {which} photo', stage: 'Preview of the before and after picture',
    noPhoto: '{name} is not a photo this browser can open.', tooBig: '{name} has more than 60 million pixels.', noDecoder: '{name} is an iPhone photo (HEIC). To open it here, the vendor folder has to be next to this page.', noVideo: 'This browser cannot make videos. The GIF works everywhere.', failed: 'That did not work: {why}', noRoom: 'The two photos barely overlap. Adjust them by hand.', three: 'Two photos are enough. The first two were used.', opening: 'Opening {name}…', language: 'Language', source: 'Source code',
  },
  'zh-Hant': {
    title: '洗前洗後工作室',
    hello: '來，把熊熊刷乾淨。', hello2: '來，把磁磚刷乾淨。',
    pitch: '再換成你自己的兩張照片，做成影片、GIF，或放在網站上的滑桿。照片不會上傳。', pitchShort: '再換成你自己的照片。照片不會上傳。',
    photos: '你的兩張照片', before: '洗前', after: '洗後', choose: '選擇照片', chooseHint: '或拖到這裡', replace: '更換{which}照片', swap: '對調', orTry: '示範', bear: '熊熊', patio: '磁磚', rendered: '示範照片是 3D 算圖，不是真實的清洗成果。',
    lineup: '對齊兩張照片', auto: '自動對齊', working: '正在比對兩張照片…',
    turned: '轉了 {a}°', larger: '放大 {z}%', smaller: '縮小 {z}%', moved: '稍微移動', tilted: '調成了同一個視角', matched: '對齊好了。洗前照片{what}。', fits: '兩張本來就對得上。', matchedBy: '找到 {n} 個相同的點。',
    different: '兩張照片差太多，沒有把握對準，所以沒有移動。', plain: '照片裡可以比對的細節太少，所以沒有移動。', manual: '已手動對齊。', off: '已關閉，照片維持原本拍攝的樣子。',
    byHand: '手動調整', handHint: '把洗前照片拖到和洗後重疊。滾輪或雙指可以縮放。', turnLeft: '向左轉', turnRight: '向右轉', bigger: '放大', tinier: '縮小', done: '完成', reset: '重來',
    reveal: '變乾淨的方式', foam: '泡泡', scrub: '刷洗', wipe: '拉過去', iris: '圓圈', fade: '淡入', speed: '速度', slow: '慢', normal: '一般', fast: '快',
    shape: '尺寸', story: '短影片、限動', post: '貼文', square: '方形', wide: '橫式', photo: '原比例', frame: '調整取景', frameHint: '拖曳選擇要露出的範圍，滾輪或雙指可以縮放。',
    wordsTitle: '畫面上的文字', label1: '第一個標籤', label2: '第二個標籤', by: '店名', byHint: '@你的店', none: '留空就不顯示',
    save: '存成', video: '影片', gif: 'GIF', page: '網頁滑桿', picture: '圖片', videoFor: 'Reels、抖音、Shorts', videoNot: '這個瀏覽器不支援', gifFor: 'LINE、聊天、Email', pageFor: '放在自己的網站', pictureFor: '貼文、列印',
    saveVideo: '存成影片', saveGif: '存成 GIF', savePage: '存成網頁滑桿', savePicture: '存成圖片', making: '製作中… {n}%', stop: '停止', stopped: '已停止，沒有存檔。', saved: '已存成 {name}（{size}）。', share: '分享', copyCode: '複製嵌入碼', copied: '已複製。',
    star: '有幫你省到時間嗎？按顆星，讓更多人找得到這個工具。', starIt: '到 GitHub 按星星', starShort: '星星',
    safeTitle: '照片只留在這台裝置。', safe: '這個頁面被禁止把任何東西送出去。頁面開頭就寫著 connect-src ‘none’ 這條規則，由瀏覽器強制執行。你可以打開開發者工具的「網路」分頁自己看。',
    honest: '照片只會移動和裁切，絕不調亮、絕不修圖。', editor: '批次處理、隱私遮蔽與專案檔在完整版編輯器。',
    play: '播放', pause: '暫停', scrubIt: '自己刷刷看', again: '再刷一次', scrubHint: '用滑鼠或手指刷刷看', settings: '設定', toPicture: '回到照片', clean: '亮晶晶！把你刷的過程存成影片吧。', cleanOwn: '亮晶晶！你剛才刷的過程就是影片了。', mine: '換我的照片', other: '再放{which}照片', stage: '洗前洗後預覽',
    noPhoto: '{name} 不是這個瀏覽器能開的照片。', tooBig: '{name} 超過 6000 萬像素。', noDecoder: '{name} 是 iPhone 照片（HEIC）。要在這裡開啟，vendor 資料夾必須和這個頁面放在一起。', noVideo: '這個瀏覽器無法製作影片，GIF 都可以用。', failed: '沒有成功：{why}', noRoom: '兩張照片幾乎沒有重疊，請手動調整。', three: '兩張就夠了，已使用前兩張。', opening: '正在開啟 {name}…', language: '語言', source: '原始碼',
  },
  ja: {
    title: 'ビフォアフ工房',
    hello: 'くまを洗ってみて。', hello2: '床を洗ってみて。',
    pitch: '次は自分の写真2枚で。動画、GIF、サイトに置けるスライダーになります。写真はどこにも送信されません。', pitchShort: '次は自分の写真で。どこにも送信されません。',
    photos: '写真を2枚', before: 'ビフォー', after: 'アフター', choose: '写真を選ぶ', chooseHint: 'ドロップもできます', replace: '{which}の写真を変更', swap: '入れ替え', orTry: 'サンプル', bear: 'くま', patio: '床', rendered: 'サンプルは3Dで描いたもので、実際の洗浄結果ではありません。',
    lineup: '2枚の位置合わせ', auto: '自動で合わせる', working: '2枚を見比べています…',
    turned: '{a}°回転', larger: '{z}%拡大', smaller: '{z}%縮小', moved: '少し移動', tilted: '同じ視点に補正', matched: '位置が合いました。ビフォーの写真を{what}しました。', fits: 'もともと位置が合っていました。', matchedBy: '一致した点は{n}か所です。',
    different: '違いが大きく確信が持てないため、動かしていません。', plain: '手がかりになる細部が少ないため、動かしていません。', manual: '手動で合わせました。', off: 'オフ。撮影したままの位置で表示しています。',
    byHand: '手動で調整', handHint: 'ビフォーの写真をドラッグしてアフターに重ねます。ホイールかピンチで拡大縮小。', turnLeft: '左に回す', turnRight: '右に回す', bigger: '大きく', tinier: '小さく', done: '完了', reset: 'やり直す',
    reveal: '変わり方', foam: '泡', scrub: 'ごしごし', wipe: 'ワイプ', iris: '円', fade: 'フェード', speed: '速さ', slow: 'ゆっくり', normal: 'ふつう', fast: '速い',
    shape: '形', story: 'リール、ストーリー', post: '投稿', square: '正方形', wide: '横長', photo: '写真のまま', frame: '見せる範囲', frameHint: 'ドラッグで見せる範囲を選びます。ホイールかピンチで拡大。',
    wordsTitle: '画面の文字', label1: '1つ目のラベル', label2: '2つ目のラベル', by: 'お店の名前', byHint: '@お店', none: '空欄なら表示しません',
    save: '保存形式', video: '動画', gif: 'GIF', page: 'Webスライダー', picture: '画像', videoFor: 'リール、TikTok、Shorts', videoNot: 'このブラウザーは非対応', gifFor: 'チャット、メール', pageFor: '自分のサイトに', pictureFor: '投稿、印刷',
    saveVideo: '動画を保存', saveGif: 'GIFを保存', savePage: 'スライダーを保存', savePicture: '画像を保存', making: '作成中… {n}%', stop: '中止', stopped: '中止しました。保存していません。', saved: '{name}（{size}）を保存しました。', share: '共有', copyCode: '埋め込みコードをコピー', copied: 'コピーしました。',
    star: 'お役に立ちましたか？スターをもらえると、ほかの人も見つけやすくなります。', starIt: 'GitHubでスターを付ける', starShort: 'スター',
    safeTitle: '写真はこの端末から出ません。', safe: 'このページは外部への送信が禁止されています。冒頭に connect-src ‘none’ という規則があり、ブラウザーが守らせます。開発者ツールの「ネットワーク」で確かめられます。',
    honest: '写真は移動と切り抜きだけ。明るくしたり、加工したりはしません。', editor: '一括処理、目隠し、プロジェクト保存はフル版エディター（中国語）にあります。',
    play: '再生', pause: '一時停止', scrubIt: '自分でこする', again: 'もう一度', scrubHint: 'マウスか指でこすってみて', settings: '設定', toPicture: '写真にもどる', clean: 'ぴかぴか！今の動きを動画に保存できます。', cleanOwn: 'ぴかぴか！今の動きが動画になりました。', mine: '自分の写真を使う', other: '{which}の写真を追加', stage: 'ビフォーアフターのプレビュー',
    noPhoto: '{name} はこのブラウザーで開ける写真ではありません。', tooBig: '{name} は6000万画素を超えています。', noDecoder: '{name} はiPhoneの写真（HEIC）です。ここで開くには、vendorフォルダーをこのページと同じ場所に置いてください。', noVideo: 'このブラウザーでは動画を作れません。GIFなら使えます。', failed: 'うまくいきませんでした：{why}', noRoom: '2枚がほとんど重なっていません。手動で合わせてください。', three: '2枚で十分です。最初の2枚を使いました。', opening: '{name} を開いています…', language: '言語', source: 'ソースコード',
  },
};

// The visitor's own language if we have it; every kind of Chinese gets the Chinese we have.
export function pickLanguage(wanted) {
  for (const w of wanted) { const l = String(w).toLowerCase(); if (l.startsWith('zh')) return 'zh-Hant'; const hit = Object.keys(WORDS).find(k => l.split('-')[0] === k.toLowerCase()); if (hit) return hit; }
  return 'en';
}

export const fill = (text, values) => text.replace(/\{(\w+)\}/g, (all, key) => values && key in values ? values[key] : all);
