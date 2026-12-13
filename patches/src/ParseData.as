package gaia.moga.data.parser
{
   public class ParseData
   {
      
      private static const IGNORED:String = "IGNORED";
      
      public function ParseData()
      {
         super();
      }
      
      public function parse(param1:String) : Object
      {
         var _loc2_:Vector.<String> = this.parseLines(param1);
         return this.parseCategories(_loc2_);
      }
      
      private function parseLines(param1:String) : Vector.<String>
      {
         var _loc4_:String = null;
         var _loc5_:int = 0;
         var _loc6_:Array = null;
         var _loc2_:Vector.<String> = Vector.<String>(param1.split(/\r\n|\r|\n/));
         var _loc3_:* = int(_loc2_.length);
         while(_loc3_--)
         {
            _loc4_ = _loc2_[_loc3_];
            _loc5_ = _loc4_.indexOf("#");
            if(_loc5_ != -1)
            {
               _loc4_ = _loc4_.substr(0,_loc5_);
            }
            _loc6_ = _loc4_.match(/\s*(.+)\s*$/);
            if(!_loc6_ || _loc6_.length == 0)
            {
               _loc2_.splice(_loc3_,1);
            }
            else
            {
               _loc2_[_loc3_] = _loc6_[1];
            }
         }
         return _loc2_;
      }
      
      private function parseCategories(param1:Vector.<String>) : Object
      {
         var _loc7_:String = null;
         var _loc8_:Array = null;
         var _loc2_:Object = {};
         var _loc3_:int = int(param1.length);
         var _loc4_:String = IGNORED;
         var _loc5_:Vector.<String> = new Vector.<String>();
         var _loc6_:int = 0;
         while(_loc6_ < _loc3_)
         {
            _loc7_ = param1[_loc6_];
            _loc8_ = _loc7_.match(/\[(.+)\]/);
            if(_loc8_ == null || _loc8_.length == 0)
            {
               _loc5_.push(_loc7_);
            }
            else
            {
               if(_loc4_ != IGNORED)
               {
                  _loc2_[_loc4_] = this.parseCategory(_loc4_,_loc5_);
               }
               _loc4_ = _loc8_[1];
               _loc5_.length = 0;
            }
            _loc6_++;
         }
         if(_loc4_ != IGNORED)
         {
            _loc2_[_loc4_] = this.parseCategory(_loc4_,_loc5_);
         }
         return _loc2_;
      }
      
      private function parseCategory(param1:String, param2:Vector.<String>) : CategoryData
      {
         var _loc6_:String = null;
         var _loc3_:String = "";
         var _loc4_:Array = param1.match(/(\S+) - (.+)\s*/);
         if(_loc4_ != null && _loc4_.length > 1)
         {
            param1 = _loc4_[1];
            _loc3_ = _loc4_[2];
         }
         var _loc5_:CategoryData = new CategoryData(param1,_loc3_);
         for each(_loc6_ in param2)
         {
            _loc4_ = _loc6_.match(/(\S+)\s*(.*\S)\s*/);
            if(_loc4_ != null && _loc4_.length > 1)
            {
               _loc5_.map[_loc4_[1]] = _loc4_[2];
            }
         }
         return _loc5_;
      }
   }
}

