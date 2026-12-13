package alecmce.ui
{
   import flash.display.Bitmap;
   import flash.display.BitmapData;
   import flash.display.DisplayObject;
   import flash.display.DisplayObjectContainer;
   import flash.display.Loader;
   import flash.display.LoaderInfo;
   import flash.display.MovieClip;
   import flash.display.Shape;
   import flash.display.Sprite;
   import flash.display.Stage;
   import flash.net.URLLoader;
   import flash.net.URLRequestMethod;
   import flash.system.System;
   import flash.utils.Dictionary;
   import flash.utils.getQualifiedClassName;
   import flash.utils.getTimer;
   import flash.events.Event;
   import flash.events.IOErrorEvent;
   import flash.events.SecurityErrorEvent;
   import flash.events.TimerEvent;
   import flash.net.URLRequest;
   import flash.system.LoaderContext;
   import flash.utils.Timer;
   
   public class AbstractAssetLoader extends AssetBase
   {
      
      protected var _className:String = "AbstractAssetLoader";
      
      protected var _retries:uint;
      
      protected var _url:String;
      
      protected var _loader:Loader;
      
      protected var _context:LoaderContext;
      
      protected var _byteLoader:Loader;
      
      protected var dO:DisplayObject;
      
      protected var bd:BitmapData;
      
      // PATCH (Ruffle): loaded animations that leave the screen keep playing in Ruffle, and the game leaves
      // many behind (battle call-outs, attack effects, dialogs). Each battle added more until the frame rate
      // collapsed. Two frames after an animation leaves the screen, pause whatever is still moving in it;
      // resume exactly those parts if the game puts it back on screen.
      private static var _offPending:Dictionary = new Dictionary(true);
      
      private static var _frozen:Dictionary = new Dictionary(true);
      
      private static var _ticker:Shape;
      
      private static var _pendingCount:int = 0;
      
      // DIAGNOSTIC PROBE (temporary): every 15 s, posts display-list and loaded-asset counts to /clientlog.
      private static var _live:Dictionary = new Dictionary(true);
      
      private static var _probe:Timer;
      
      private static var _frames:Dictionary = new Dictionary(true);
      
      private static var _probeStage:Stage;
      
      private static var _made:int = 0;
      
      private static var _disposed:int = 0;
      
      private static var _n:int;
      
      private static var _playing:int;
      
      public function AbstractAssetLoader(param1:String, param2:Sprite = null, param3:int = 3)
      {
         super();
         this._url = param1;
         this._retries = param3;
         this._context = new LoaderContext();
         this._context.checkPolicyFile = true;
         ++_made;
         if(!_probe)
         {
            addEventListener(Event.ADDED_TO_STAGE,this.onProbeStage);
         }
         if(param2)
         {
            addChild(param2);
         }
      }
      
      override public function get content() : DisplayObject
      {
         return this._loader ? this._loader.content : null;
      }
      
      private function onProbeStage(param1:Event) : void
      {
         removeEventListener(Event.ADDED_TO_STAGE,this.onProbeStage);
         if(!_probe && Boolean(stage))
         {
            _probeStage = stage;
            _probe = new Timer(10000);
            _probe.addEventListener(TimerEvent.TIMER,runProbe);
            _probe.start();
         }
      }
      
      private static function countTree(param1:DisplayObject) : void
      {
         var _loc2_:int = 0;
         ++_n;
         var _loc3_:MovieClip = param1 as MovieClip;
         if(Boolean(_loc3_) && _loc3_.totalFrames > 1)
         {
            // "playing" = its frame number changed since the last probe (isPlaying is unreliable here).
            if(_frames[_loc3_] !== undefined && _frames[_loc3_] != _loc3_.currentFrame)
            {
               ++_playing;
            }
            _frames[_loc3_] = _loc3_.currentFrame;
         }
         var _loc4_:DisplayObjectContainer = param1 as DisplayObjectContainer;
         if(_loc4_)
         {
            _loc2_ = 0;
            while(_loc2_ < _loc4_.numChildren)
            {
               try
               {
                  countTree(_loc4_.getChildAt(_loc2_));
               }
               catch(e:Error)
               {
               }
               _loc2_++;
            }
         }
      }
      
      private static function label(param1:DisplayObject) : String
      {
         var _loc2_:String = getQualifiedClassName(param1);
         var _loc3_:int = _loc2_.lastIndexOf(":");
         return (_loc3_ >= 0 ? _loc2_.substr(_loc3_ + 1) : _loc2_) + "/" + param1.name;
      }
      
      private static function branches(param1:DisplayObjectContainer, param2:int, param3:String, param4:Array) : void
      {
         var _loc5_:int = 0;
         var _loc6_:DisplayObject = null;
         var _loc7_:DisplayObjectContainer = null;
         _loc5_ = 0;
         while(_loc5_ < param1.numChildren)
         {
            _loc6_ = param1.getChildAt(_loc5_);
            _n = 0;
            _playing = 0;
            countTree(_loc6_);
            if(_n >= 25)
            {
               param4.push({"k":param3 + label(_loc6_) + (_loc6_.visible ? "" : "(hidden)"),"n":_n,"p":_playing});
            }
            _loc7_ = _loc6_ as DisplayObjectContainer;
            if(param2 > 0 && Boolean(_loc7_) && _n >= 25)
            {
               branches(_loc7_,param2 - 1,param3 + "  ",param4);
            }
            _loc5_++;
         }
      }
      
      private static function runProbe(param1:TimerEvent) : void
      {
         var key:Object = null;
         var url:String = null;
         var d:DisplayObject = null;
         var parts:Array = null;
         var line:String = null;
         var req:URLRequest = null;
         var t0:int = getTimer();
         var out:Array = [];
         var off:int = 0;
         var offPlaying:int = 0;
         var offObjects:int = 0;
         var onList:int = 0;
         var byUrl:Object = {};
         try
         {
            _n = 0;
            _playing = 0;
            countTree(_probeStage);
            out.push("PROBE stage objects=" + _n + " playing=" + _playing + " mem=" + Math.round(System.totalMemory / 1048576) + "MB loaders made=" + _made + " disposed=" + _disposed);
            for(key in _live)
            {
               d = key as DisplayObject;
               if(d)
               {
                  if(d.stage)
                  {
                     onList++;
                  }
                  else
                  {
                     off++;
                     _n = 0;
                     _playing = 0;
                     countTree(d);
                     offObjects += _n;
                     offPlaying += _playing;
                     if(_playing > 0)
                     {
                        url = String(_live[key]);
                        url = url.substr(url.lastIndexOf("/assets/") + 1);
                        byUrl[url] = int(byUrl[url]) + _playing;
                     }
                  }
               }
            }
            out.push(" live loaded assets: on stage=" + onList + " off stage=" + off + " (objects " + offObjects + ", playing " + offPlaying + ")");
            parts = [];
            for(url in byUrl)
            {
               parts.push({"u":url,"p":byUrl[url]});
            }
            parts.sortOn("p",Array.NUMERIC | Array.DESCENDING);
            line = "";
            while(parts.length > 0 && line.length < 900)
            {
               key = parts.shift();
               line += " " + key.u + "=" + key.p;
            }
            if(line.length)
            {
               out.push(" off-stage still playing:" + line);
            }
            parts = [];
            branches(_probeStage,9,"",parts);
            for each(key in parts)
            {
               out.push(" " + key.k + " n=" + key.n + " p=" + key.p);
            }
            out.push(" probe took " + (getTimer() - t0) + "ms");
            req = new URLRequest("/clientlog");
            req.method = URLRequestMethod.POST;
            req.data = out.join("\n");
            new URLLoader().load(req);
         }
         catch(e:Error)
         {
            req = new URLRequest("/clientlog");
            req.method = URLRequestMethod.POST;
            req.data = "PROBE failed: " + e.message + " " + e.getStackTrace() + " partial: " + out.join(" | ");
            new URLLoader().load(req);
         }
      }
      
      override public function dispose(param1:Boolean = true) : void
      {
         ++_disposed;
         // PATCH (Ruffle): Loader.unloadAndStop() is only a stub in Ruffle, so finished scenes and Moga
         // animations kept playing off-screen and the game slowed down over a session. Stop them here.
         if(this.dO)
         {
            stopTree(this.dO);
            if(this.dO.parent)
            {
               this.dO.parent.removeChild(this.dO);
            }
            this.dO = null;
         }
         if(this._byteLoader)
         {
            try
            {
               if(this._byteLoader.content)
               {
                  stopTree(this._byteLoader.content);
               }
               this._byteLoader.unload();
            }
            catch(e1:Error)
            {
            }
            this._byteLoader = null;
         }
         super.dispose(param1);
         if(this._loader)
         {
            if(this._loader.parent == this)
            {
               removeChild(this._loader);
            }
            this.removeEventListeners();
            this._loader.contentLoaderInfo.addEventListener(IOErrorEvent.IO_ERROR,this.disposedIOError,false,0,true);
            try
            {
               if(this._loader.content)
               {
                  stopTree(this._loader.content);
               }
            }
            catch(e2:Error)
            {
            }
            try
            {
               this._loader.close();
            }
            catch(e3:Error)
            {
            }
            try
            {
               this._loader.unload();
            }
            catch(e4:Error)
            {
            }
            this._loader = null;
         }
      }
      
      private static function stopTree(param1:DisplayObject) : void
      {
         var _loc3_:int = 0;
         var _loc2_:MovieClip = param1 as MovieClip;
         if(_loc2_)
         {
            _loc2_.stop();
         }
         var _loc4_:DisplayObjectContainer = param1 as DisplayObjectContainer;
         if(_loc4_)
         {
            _loc3_ = _loc4_.numChildren - 1;
            while(_loc3_ >= 0)
            {
               try
               {
                  stopTree(_loc4_.getChildAt(_loc3_));
               }
               catch(e:Error)
               {
               }
               _loc3_--;
            }
         }
      }
      
      private static function watchContent(param1:DisplayObject) : void
      {
         if(param1 == null)
         {
            return;
         }
         param1.addEventListener(Event.REMOVED_FROM_STAGE,onContentRemoved,false,0,true);
         param1.addEventListener(Event.ADDED_TO_STAGE,onContentAdded,false,0,true);
      }
      
      private static function snapshot(param1:DisplayObject, param2:Dictionary) : void
      {
         var _loc3_:int = 0;
         var _loc4_:MovieClip = param1 as MovieClip;
         if(Boolean(_loc4_) && _loc4_.totalFrames > 1)
         {
            param2[_loc4_] = _loc4_.currentFrame;
         }
         var _loc5_:DisplayObjectContainer = param1 as DisplayObjectContainer;
         if(_loc5_)
         {
            _loc3_ = 0;
            while(_loc3_ < _loc5_.numChildren)
            {
               try
               {
                  snapshot(_loc5_.getChildAt(_loc3_),param2);
               }
               catch(e:Error)
               {
               }
               _loc3_++;
            }
         }
      }
      
      private static function onContentRemoved(param1:Event) : void
      {
         var _loc2_:DisplayObject = param1.currentTarget as DisplayObject;
         if(!_loc2_ || _frozen[_loc2_] != null)
         {
            return;
         }
         var _loc3_:Dictionary = new Dictionary(true);
         snapshot(_loc2_,_loc3_);
         _offPending[_loc2_] = {"frames":_loc3_,"ticks":0};
         ++_pendingCount;
         if(!_ticker)
         {
            _ticker = new Shape();
         }
         if(!_ticker.hasEventListener(Event.ENTER_FRAME))
         {
            _ticker.addEventListener(Event.ENTER_FRAME,onTick);
         }
      }
      
      private static function onTick(param1:Event) : void
      {
         var _loc2_:Object = null;
         var _loc3_:DisplayObject = null;
         var _loc4_:Object = null;
         var _loc5_:Object = null;
         var _loc6_:MovieClip = null;
         var _loc7_:Array = null;
         var _loc8_:Array = [];
         for(_loc2_ in _offPending)
         {
            _loc3_ = _loc2_ as DisplayObject;
            _loc4_ = _offPending[_loc2_];
            if(!_loc3_ || _loc3_.stage != null)
            {
               _loc8_.push(_loc2_);
            }
            else if(++_loc4_.ticks >= 2)
            {
               _loc7_ = [];
               for(_loc5_ in _loc4_.frames)
               {
                  _loc6_ = _loc5_ as MovieClip;
                  if(Boolean(_loc6_) && _loc6_.currentFrame != _loc4_.frames[_loc5_])
                  {
                     _loc6_.stop();
                     _loc7_.push(_loc6_);
                  }
               }
               if(_loc7_.length)
               {
                  _frozen[_loc3_] = _loc7_;
               }
               _loc8_.push(_loc2_);
            }
         }
         for each(_loc2_ in _loc8_)
         {
            delete _offPending[_loc2_];
            --_pendingCount;
         }
         if(_pendingCount <= 0)
         {
            _pendingCount = 0;
            _ticker.removeEventListener(Event.ENTER_FRAME,onTick);
         }
      }
      
      private static function onContentAdded(param1:Event) : void
      {
         var _loc3_:MovieClip = null;
         var _loc2_:DisplayObject = param1.currentTarget as DisplayObject;
         if(!_loc2_)
         {
            return;
         }
         if(_offPending[_loc2_] != null)
         {
            delete _offPending[_loc2_];
            --_pendingCount;
         }
         var _loc4_:Array = _frozen[_loc2_] as Array;
         if(_loc4_)
         {
            delete _frozen[_loc2_];
            for each(_loc3_ in _loc4_)
            {
               _loc3_.play();
            }
         }
      }
      
      override protected function onInit() : void
      {
         if(!this._url || this._url == "")
         {
            throw new Error("Attempting to init() a " + this._className + " with no url");
         }
         this._loader = new Loader();
         this._loader.contentLoaderInfo.addEventListener(Event.INIT,this.onLoadInit);
         this._loader.contentLoaderInfo.addEventListener(Event.COMPLETE,this.onLoadInit);
         this._loader.contentLoaderInfo.addEventListener(SecurityErrorEvent.SECURITY_ERROR,this.onSecurityError);
         this._loader.contentLoaderInfo.addEventListener(IOErrorEvent.IO_ERROR,this.onIOError);
         this._loader.load(new URLRequest(this._url),this._context);
      }
      
      protected function onIOError(param1:IOErrorEvent) : void
      {
         if(this._retries--)
         {
            this._loader.load(new URLRequest(this._url),this._context);
         }
         else
         {
            this.removeEventListeners();
            assetError("IO Error loading " + this._url);
         }
      }
      
      private function disposedIOError(param1:IOErrorEvent) : void
      {
         trace("IOError after asset disposal: " + param1.text);
      }
      
      protected function onSecurityError(param1:SecurityErrorEvent) : void
      {
         assetError("Security Error loading " + this._url);
      }
      
      protected function onLoadInit(param1:Event) : void
      {
         var sprt:Sprite = null;
         var t:Timer = null;
         var event:Event = param1;
         var lInfo:LoaderInfo = event.target as LoaderInfo;
         try
         {
            this.dO = lInfo.loader.content;
         }
         catch(err:SecurityError)
         {
            sprt = new Sprite();
            _byteLoader = new Loader();
            _byteLoader.loadBytes(event.target.bytes);
            t = new Timer(1000,1);
            t.addEventListener(TimerEvent.TIMER,delayDraw);
            t.start();
            return;
         }
         this.removeEventListeners();
         if(numChildren)
         {
            removeChildAt(0);
         }
         addChild(this.dO);
         watchContent(this.dO);
         _live[this.dO] = this._url;
         assetComplete();
      }
      
      private function delayDraw(param1:TimerEvent) : void
      {
         this.bd = new BitmapData(this._byteLoader.content.width,this._byteLoader.content.height);
         this.bd.draw(MovieClip(this._byteLoader.content));
         this.dO = new Bitmap(this.bd);
         addChild(this.dO);
         watchContent(this.dO);
         assetComplete();
      }
      
      protected function removeEventListeners() : void
      {
         if(!this._loader)
         {
            return;
         }
         this._loader.contentLoaderInfo.removeEventListener(Event.COMPLETE,this.onLoadInit);
         this._loader.contentLoaderInfo.removeEventListener(Event.INIT,this.onLoadInit);
         this._loader.contentLoaderInfo.removeEventListener(SecurityErrorEvent.SECURITY_ERROR,this.onSecurityError);
         this._loader.contentLoaderInfo.removeEventListener(IOErrorEvent.IO_ERROR,this.onIOError);
      }
   }
}

