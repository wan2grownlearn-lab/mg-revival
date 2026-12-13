package gaia.moga.story.model
{
   import gaia.moga.story.view.ui.SpeechBubbleEnd;
   
   public class StoryModel
   {
      
      private static const BACKGROUND:String = "background";
      
      private static const FOREGROUND:String = "foreground";
      
      private static const IGNORED:String = "IGNORED";
      
      private static const PLAYER:String = "PLAYER";
      
      private var source:String;
      
      private var _assets:Vector.<StoryAsset>;
      
      private var _story:Vector.<StoryAction>;
      
      private var _map:Object;
      
      private var _index:int;
      
      private var player:StoryPlayer;
      
      private var useLeftArrow:Boolean;
      
      private var actorStaysForPlayerSpeech:Boolean;
      
      private var actorStaysForAnim:Boolean;
      
      private var npcBubbleX:int;
      
      private var npcBubbleY:int;
      
      private var playerBubbleX:int;
      
      private var playerBubbleY:int;
      
      public var canSkip:Boolean;
      
      public function StoryModel(param1:String)
      {
         super();
         this.source = param1;
         this._assets = new Vector.<StoryAsset>();
         this._story = new Vector.<StoryAction>();
         this._map = {};
         this._index = -1;
         this.canSkip = true;
         this.init();
      }
      
      private function init() : void
      {
         var _loc1_:Vector.<String> = this.parseLines();
         this.parseCategories(_loc1_);
      }
      
      private function parseLines() : Vector.<String>
      {
         var _loc3_:String = null;
         var _loc4_:int = 0;
         var _loc5_:Array = null;
         var _loc1_:Vector.<String> = Vector.<String>(this.source.split(/\r\n|\r|\n/));
         var _loc2_:* = int(_loc1_.length);
         while(_loc2_--)
         {
            _loc3_ = _loc1_[_loc2_];
            _loc4_ = _loc3_.indexOf("#");
            if(_loc4_ != -1)
            {
               _loc3_ = _loc3_.substr(0,_loc4_);
            }
            _loc5_ = _loc3_.match(/\s*(.+)\s*$/);
            if(!_loc5_ || _loc5_.length == 0)
            {
               _loc1_.splice(_loc2_,1);
            }
            else
            {
               _loc1_[_loc2_] = _loc5_[1];
            }
         }
         return _loc1_;
      }
      
      private function parseCategories(param1:Vector.<String>) : void
      {
         var _loc6_:String = null;
         var _loc7_:Array = null;
         var _loc2_:int = int(param1.length);
         var _loc3_:String = IGNORED;
         var _loc4_:Vector.<String> = new Vector.<String>();
         var _loc5_:int = 0;
         while(_loc5_ < _loc2_)
         {
            _loc6_ = param1[_loc5_];
            _loc7_ = _loc6_.match(/\[(.+)\]/);
            if(!_loc7_ || _loc7_.length == 0)
            {
               _loc4_.push(_loc6_);
            }
            else
            {
               if(_loc3_ != IGNORED)
               {
                  this.parseCategory(_loc3_,_loc4_);
               }
               _loc3_ = _loc7_[1];
               _loc4_.length = 0;
            }
            _loc5_++;
         }
         this.parseCategory(_loc3_,_loc4_);
      }
      
      private function parseCategory(param1:String, param2:Vector.<String>) : void
      {
         var _loc3_:Array = param1.match(/([^\s\-]+)/g);
         param1 = _loc3_[0].toUpperCase();
         var _loc4_:String = _loc3_.length > 1 ? _loc3_[1].toUpperCase() : "";
         switch(param1)
         {
            case "SETTINGS":
               this.parseSettings(param2);
               break;
            case "BACKGROUND":
               this.parseBackground(_loc4_,param2);
               break;
            case "FOREGROUND":
               this.parseForeground(_loc4_,param2);
               break;
            case "PLAYER":
               this.parsePlayer(param2);
               break;
            case "CHARACTER":
               this.parseCharacter(_loc4_,param2);
               break;
            case "ANIM":
               this.parseAnim(_loc4_,param2);
               break;
            case "STORY":
               this.parseStory(param2);
         }
      }
      
      private function parseSettings(param1:Vector.<String>) : void
      {
         var _loc2_:String = null;
         var _loc3_:Array = null;
         for each(_loc2_ in param1)
         {
            _loc3_ = _loc2_.match(/(\S+)\s*(\S+)/);
            if(!(_loc3_ != null && _loc3_.length > 1))
            {
               continue;
            }
            switch(_loc3_[1])
            {
               case "USE_LEFT_ARROW":
                  this.useLeftArrow = _loc3_[2].toLowerCase() == "yes";
                  break;
               case "ACTOR_STAYS_FOR_PLAYER_SPEECH":
                  this.actorStaysForPlayerSpeech = _loc3_[2].toLowerCase() == "yes";
                  break;
               case "ACTOR_STAYS_FOR_ANIM":
                  this.actorStaysForAnim = _loc3_[2].toLowerCase() == "yes";
                  break;
               case "PLAYER_BUBBLE_X":
                  this.playerBubbleX = _loc3_[2];
                  break;
               case "PLAYER_BUBBLE_Y":
                  this.playerBubbleY = _loc3_[2];
                  break;
               case "NPC_BUBBLE_X":
                  this.npcBubbleX = _loc3_[2];
                  break;
               case "NPC_BUBBLE_Y":
                  this.npcBubbleY = _loc3_[2];
                  break;
               case "CAN_SKIP":
                  this.canSkip = _loc3_[2].toLowerCase() == "yes";
            }
         }
      }
      
      private function parseBackground(param1:String, param2:Vector.<String>) : void
      {
         var _loc3_:Boolean = param1 != null && param1 != "";
         var _loc4_:StoryBackground = new StoryBackground(_loc3_ ? param1 : BACKGROUND,param2[0]);
         this._map[param1] = _loc4_;
         this._assets.push(_loc4_);
         if(!_loc3_)
         {
            this._story.push(new StoryAction(_loc4_,StoryCode.BACKGROUND));
         }
      }
      
      private function parseForeground(param1:String, param2:Vector.<String>) : void
      {
         var _loc3_:Boolean = param1 != null && param1 != "";
         var _loc4_:StoryBackground = new StoryBackground(_loc3_ ? param1 : FOREGROUND,param2[0]);
         this._map[param1] = _loc4_;
         this._assets.push(_loc4_);
         if(!_loc3_)
         {
            this._story.push(new StoryAction(_loc4_,StoryCode.FOREGROUND));
         }
      }
      
      private function parsePlayer(param1:Vector.<String>) : void
      {
         var _loc2_:String = null;
         var _loc3_:String = null;
         var _loc4_:Array = null;
         for each(_loc3_ in param1)
         {
            _loc4_ = _loc3_.match(/NAME\s*(.+)/);
            if(_loc4_ != null && _loc4_.length > 1)
            {
               _loc2_ = _loc4_[1];
            }
         }
         this.player = new StoryPlayer(_loc2_);
         this._map[PLAYER] = this.player;
      }
      
      private function parseCharacter(param1:String, param2:Vector.<String>) : void
      {
         var _loc3_:String = null;
         var _loc4_:String = null;
         var _loc5_:Array = null;
         var _loc6_:String = null;
         var _loc7_:StoryCharacter = null;
         for each(_loc6_ in param2)
         {
            _loc5_ = _loc6_.match(/NAME\s*(.+)/);
            if(_loc5_ != null && _loc5_.length > 1)
            {
               _loc3_ = _loc5_[1];
            }
            else
            {
               _loc5_ = _loc6_.match(/ASSET\s*(.+)/);
               if(_loc5_ != null && _loc5_.length > 1)
               {
                  _loc4_ = _loc5_[1];
               }
            }
         }
         _loc7_ = new StoryCharacter(param1,_loc3_,_loc4_);
         this._map[param1] = _loc7_;
         this._assets.push(_loc7_);
      }
      
      private function parseAnim(param1:String, param2:Vector.<String>) : void
      {
         var _loc3_:String = null;
         var _loc4_:String = null;
         var _loc5_:StoryAnim = null;
         var _loc6_:Array = null;
         for each(_loc4_ in param2)
         {
            _loc6_ = _loc4_.match(/ASSET\s*(.+)/);
            if(_loc6_ != null && _loc6_.length > 1)
            {
               _loc3_ = _loc6_[1];
            }
         }
         _loc5_ = new StoryAnim(param1,_loc3_);
         this._map[param1] = _loc5_;
         this._assets.push(_loc5_);
      }
      
      private function parseStory(param1:Vector.<String>) : void
      {
         var _loc5_:Array = null;
         var _loc6_:String = null;
         var _loc7_:StoryAsset = null;
         var _loc2_:StorySettings = new StorySettings();
         var _loc3_:uint = param1.length;
         var _loc4_:int = 0;
         for(; _loc4_ < _loc3_; _loc4_++)
         {
            _loc5_ = param1[_loc4_].match(/(\S+)\s*(.*)\s*/);
            if(!_loc5_ || _loc5_.length < 2)
            {
               continue;
            }
            _loc6_ = _loc5_[1];
            if(_loc6_ == PLAYER)
            {
               this.parseStoryPlayer(_loc2_,_loc5_[2]);
               continue;
            }
            _loc7_ = this._map[_loc5_[1]];
            if(!_loc7_)
            {
               continue;
            }
            switch(_loc7_.type)
            {
               case StoryBackground.BACKGROUND:
                  this.parseStoryBackground(_loc2_,_loc7_ as StoryBackground);
                  break;
               case StoryForeground.FOREGROUND:
                  this.parseStoryForeground(_loc2_,_loc7_ as StoryForeground);
                  break;
               case StoryCharacter.CHARACTER:
                  this.parseStoryCharacter(_loc2_,_loc7_ as StoryCharacter,_loc5_[2]);
                  break;
               case StoryAnim.ANIM:
                  this.parseStoryAnim(_loc2_,_loc7_ as StoryAnim);
            }
         }
         this._story.push(new StoryAction(null,StoryCode.END));
      }
      
      private function parseStoryPlayer(param1:StorySettings, param2:String) : void
      {
         var _loc3_:StoryAsset = this.player;
         var _loc4_:StoryAsset = param1.actor;
         if(_loc4_ != null && _loc4_ != this.player)
         {
            if(this.actorStaysForPlayerSpeech)
            {
               _loc3_ = param1.actor;
            }
            else
            {
               this._story.push(new StoryAction(param1.actor,StoryCode.OUT));
            }
         }
         var _loc5_:StoryAction = new StoryAction(this.player,StoryCode.PLAYER_TALK);
         _loc5_.name = (this.player as StoryPlayer).name;
         this.parseTextAction(param1,_loc5_,param2);
         _loc5_.x = this.playerBubbleX;
         _loc5_.y = this.playerBubbleY;
         this._story.push(_loc5_);
         param1.actor = _loc3_;
      }
      
      private function parseStoryBackground(param1:StorySettings, param2:StoryBackground) : void
      {
         var _loc3_:StoryAction = new StoryAction(param2,StoryCode.BACKGROUND);
         _loc3_.replacement = param1.currentBackground;
         param1.currentBackground = param2;
         this._story.push(_loc3_);
      }
      
      private function parseStoryForeground(param1:StorySettings, param2:StoryForeground) : void
      {
         var _loc3_:StoryAction = new StoryAction(param2,StoryCode.FOREGROUND);
         _loc3_.replacement = param1.currentForeground;
         param1.currentForeground = _loc3_.replacement;
         this._story.push(_loc3_);
      }
      
      private function parseStoryCharacter(param1:StorySettings, param2:StoryCharacter, param3:String) : void
      {
         var _loc6_:StoryAction = null;
         var _loc4_:Boolean = param3 == "OUT";
         var _loc5_:StoryAsset = param1.actor;
         if(_loc5_ != param2)
         {
            if(_loc5_ != null && _loc5_ != this.player)
            {
               this._story.push(new StoryAction(_loc5_,StoryCode.OUT));
            }
            if(!_loc4_)
            {
               this._story.push(new StoryAction(param2,StoryCode.IN));
            }
         }
         else if(_loc4_)
         {
            this._story.push(new StoryAction(param2,StoryCode.OUT));
         }
         if(param3 != "" && param3 != "IN" && !_loc4_)
         {
            _loc6_ = new StoryAction(param2,StoryCode.NPC_TALK);
            _loc6_.name = (param2 as StoryCharacter).name;
            this.parseTextAction(param1,_loc6_,param3);
            _loc6_.x = this.npcBubbleX;
            _loc6_.y = this.npcBubbleY;
            this._story.push(_loc6_);
         }
         param1.actor = _loc4_ ? null : param2;
      }
      
      private function parseTextAction(param1:StorySettings, param2:StoryAction, param3:String) : void
      {
         var _loc5_:int = 0;
         var _loc4_:Boolean = this.useLeftArrow && param1.textCount++ > 0;
         _loc5_ = param3.indexOf("{OK}");
         if(_loc5_ != -1)
         {
            param2.end = _loc4_ ? SpeechBubbleEnd.OK : SpeechBubbleEnd.OK_WITHOUT_LEFT_ARROW;
            param2.text = param3.replace("{OK}","");
         }
         else
         {
            _loc5_ = param3.indexOf("{ACCEPT}");
            if(_loc5_ != -1)
            {
               param2.end = _loc4_ ? SpeechBubbleEnd.ACCEPT : SpeechBubbleEnd.ACCEPT_WITHOUT_LEFT_ARROW;
               param2.text = param3.replace("{ACCEPT}","");
            }
            else
            {
               param2.end = _loc4_ ? SpeechBubbleEnd.ARROWS : SpeechBubbleEnd.RIGHT_ARROW;
               param2.text = param3;
            }
         }
      }
      
      private function parseStoryAnim(param1:StorySettings, param2:StoryAnim) : void
      {
         var _loc3_:StoryAsset = param1.actor;
         if(_loc3_ != null && _loc3_ != this.player && !this.actorStaysForAnim)
         {
            this._story.push(new StoryAction(_loc3_,StoryCode.OUT));
         }
         this._story.push(new StoryAction(param2,StoryCode.PLAY));
         param1.actor = this.actorStaysForAnim ? _loc3_ : null;
      }
      
      public function get assets() : Vector.<StoryAsset>
      {
         return this._assets;
      }
      
      public function back() : Vector.<StoryAction>
      {
         var _loc2_:StoryAction = null;
         var _loc3_:StoryCode = null;
         var _loc1_:Vector.<StoryAction> = new Vector.<StoryAction>();
         while(--this._index >= 0)
         {
            _loc2_ = this._story[this._index];
            _loc3_ = _loc2_.code;
            if(_loc3_ != StoryCode.PLAY)
            {
               _loc1_.push(_loc2_);
               if(_loc3_ == StoryCode.PLAYER_TALK || _loc3_ == StoryCode.NPC_TALK)
               {
                  break;
               }
            }
         }
         this.removeRedundantInsAndOuts(_loc1_);
         return _loc1_;
      }
      
      private function removeRedundantInsAndOuts(param1:Vector.<StoryAction>) : void
      {
         var _loc2_:StoryAsset = null;
         var _loc6_:StoryAction = null;
         var _loc7_:StoryAsset = null;
         var _loc8_:StoryCode = null;
         var _loc9_:Boolean = false;
         var _loc10_:Boolean = false;
         var _loc3_:int = -1;
         var _loc4_:int = -1;
         var _loc5_:* = 0;
         while(_loc5_ < param1.length)
         {
            _loc6_ = param1[_loc5_];
            _loc7_ = _loc6_.element;
            _loc8_ = _loc6_.code;
            _loc9_ = _loc8_ == StoryCode.OUT;
            _loc10_ = _loc8_ == StoryCode.IN;
            if(!(!_loc9_ && !_loc10_))
            {
               if(_loc2_ == _loc7_)
               {
                  if(_loc9_ && _loc3_ != -1)
                  {
                     param1.splice(_loc5_--,1);
                     param1.splice(_loc3_,1);
                  }
                  else if(_loc10_ && _loc4_ != -1)
                  {
                     param1.splice(_loc5_--,1);
                     param1.splice(_loc4_,1);
                  }
               }
               _loc2_ = _loc7_;
               _loc3_ = _loc10_ ? int(_loc5_) : -1;
               _loc4_ = _loc9_ ? int(_loc5_) : -1;
            }
            _loc5_++;
         }
      }
      
      public function iterate() : StoryAction
      {
         if(++this._index == this._story.length)
         {
            this._index = this._story.length - 1;
            return null;
         }
         return this._story[this._index];
      }
   }
}

import gaia.moga.story.model.StoryAsset;

class StorySettings
{
   
   public var actor:StoryAsset;
   
   public var textCount:uint;
   
   public var currentBackground:StoryAsset;
   
   public var currentForeground:StoryAsset;
   
   public function StorySettings()
   {
      super();
   }
}
