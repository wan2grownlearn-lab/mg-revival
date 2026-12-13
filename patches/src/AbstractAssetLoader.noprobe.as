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
   import flash.events.Event;
   import flash.events.IOErrorEvent;
   import flash.events.SecurityErrorEvent;
   import flash.events.TimerEvent;
   import flash.net.URLRequest;
   import flash.system.LoaderContext;
   import flash.utils.Dictionary;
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
      // Content that finishes loading while off screen (e.g. the battle "highlight" overlay, which is only drawn
      // into a picture and never shown) gets the same treatment if it is still off screen ~2 seconds later.
      // Ruffle does not free weak Dictionary keys, so nothing here may keep a lasting global reference: the
      // waiting list only holds an item for those few frames, and each paused asset carries its own resume
      // listener (a global list of paused assets kept every old screen alive and slowed the game per battle).
      private static var _pending:Array = [];
      
      private static var _ticker:Shape;
      
      public function AbstractAssetLoader(param1:String, param2:Sprite = null, param3:int = 3)
      {
         super();
         this._url = param1;
         this._retries = param3;
         this._context = new LoaderContext();
         this._context.checkPolicyFile = true;
         if(param2)
         {
            addChild(param2);
         }
      }
      
      override public function get content() : DisplayObject
      {
         return this._loader ? this._loader.content : null;
      }
      
      override public function dispose(param1:Boolean = true) : void
      {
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
         param1.addEventListener(Event.REMOVED_FROM_STAGE,onContentRemoved);
         param1.addEventListener(Event.ADDED_TO_STAGE,onContentAdded);
         if(param1.stage == null)
         {
            markPending(param1,48);
         }
      }
      
      private static function snapshot(param1:DisplayObject, param2:Array) : void
      {
         var _loc3_:int = 0;
         var _loc4_:MovieClip = param1 as MovieClip;
         if(Boolean(_loc4_) && _loc4_.totalFrames > 1)
         {
            param2.push(_loc4_,_loc4_.currentFrame);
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
         markPending(param1.currentTarget as DisplayObject,2);
      }
      
      private static function pendingIndex(param1:DisplayObject) : int
      {
         var _loc2_:int = 0;
         while(_loc2_ < _pending.length)
         {
            if(_pending[_loc2_].d == param1)
            {
               return _loc2_;
            }
            _loc2_++;
         }
         return -1;
      }
      
      private static function markPending(param1:DisplayObject, param2:int) : void
      {
         if(!param1)
         {
            return;
         }
         var _loc3_:Array = [];
         snapshot(param1,_loc3_);
         var _loc4_:Object = {"d":param1,"frames":_loc3_,"ticks":0,"need":param2};
         var _loc5_:int = pendingIndex(param1);
         if(_loc5_ >= 0)
         {
            _pending[_loc5_] = _loc4_;
         }
         else
         {
            _pending.push(_loc4_);
         }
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
         var _loc4_:Array = null;
         var _loc5_:Array = null;
         var _loc6_:MovieClip = null;
         var _loc7_:int = 0;
         var _loc8_:Array = [];
         for each(_loc2_ in _pending)
         {
            _loc3_ = _loc2_.d as DisplayObject;
            if(!_loc3_ || _loc3_.stage != null)
            {
               continue;
            }
            if(++_loc2_.ticks < _loc2_.need)
            {
               _loc8_.push(_loc2_);
               continue;
            }
            _loc4_ = _loc2_.frames as Array;
            _loc5_ = [];
            _loc7_ = 0;
            while(_loc7_ < _loc4_.length)
            {
               _loc6_ = _loc4_[_loc7_] as MovieClip;
               if(Boolean(_loc6_) && _loc6_.currentFrame != _loc4_[_loc7_ + 1])
               {
                  _loc6_.stop();
                  _loc5_.push(_loc6_);
               }
               _loc7_ += 2;
            }
            if(_loc5_.length)
            {
               _loc3_.addEventListener(Event.ADDED_TO_STAGE,resumer(_loc3_,_loc5_));
            }
         }
         _pending = _loc8_;
         if(_pending.length == 0)
         {
            _ticker.removeEventListener(Event.ENTER_FRAME,onTick);
         }
      }
      
      private static function resumer(param1:DisplayObject, param2:Array) : Function
      {
         var d:DisplayObject = param1;
         var paused:Array = param2;
         var fn:Function = function(param1:Event):void
         {
            var _loc2_:MovieClip = null;
            d.removeEventListener(Event.ADDED_TO_STAGE,fn);
            for each(_loc2_ in paused)
            {
               _loc2_.play();
            }
            paused = null;
         };
         return fn;
      }
      
      private static function onContentAdded(param1:Event) : void
      {
         var _loc2_:int = pendingIndex(param1.currentTarget as DisplayObject);
         if(_loc2_ >= 0)
         {
            _pending.splice(_loc2_,1);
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

