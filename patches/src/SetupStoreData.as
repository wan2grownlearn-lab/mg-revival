package gaia.moga.shop.service
{
   import com.adobe.serialization.json.JSON;
   import com.gaiaonline.monster.model.PlayerModel;
   import com.gaiaonline.monster.model.vo.StoreItemVO;
   import com.gaiaonline.monster.service.GSIDataService;
   import com.gaiaonline.monster.service.process.GSIProcess;
   import flash.external.ExternalInterface;
   import gaia.lib.Cookie;
   import gaia.moga.luckChest.model.LuckChestModel;
   import gaia.moga.shop.model.StoreModel;
   
   public class SetupStoreData extends GSIProcess
   {
      
      private static const LUCK_CHEST_ID:uint = 100;
      
      private static const DAILY_DEAL_ID_A:int = 101;
      
      private static const DAILY_DEAL_ID_B:int = 104;
      
      private static const DAILY_SALE_ID_A:int = 102;
      
      private static const DAILY_SALE_ID_B:int = 103;
      
      [Inject]
      public var model:StoreModel;
      
      [Inject]
      public var server:GSIDataService;
      
      [Inject]
      public var luckChestModel:LuckChestModel;
      
      [Inject]
      public var player:PlayerModel;
      
      [Inject]
      public var cookie:Cookie;
      
      public function SetupStoreData()
      {
         super("SetupStoreData");
      }
      
      override protected function onInit() : void
      {
         this.server.getStore(this);
         // PATCH: the shop no longer goes through the page's JavaScript (see parse), so this callback is
         // optional; the desktop Ruffle player has no page to register it with.
         try
         {
            ExternalInterface.addCallback("onParseData",this.onParseData);
         }
         catch(e:Error)
         {
         }
      }
      
      override protected function parse(param1:Object) : Boolean
      {
         // PATCH: Facebook's page only added price text and handed the same data straight back, so read it
         // directly. This lets the shop work in the desktop Ruffle player as well as the browser.
         this.onParseData(com.adobe.serialization.json.JSON.decode(com.adobe.serialization.json.JSON.encode(param1)));
         return true;
      }
      
      public function onParseData(param1:*) : void
      {
         var _loc3_:String = null;
         var _loc4_:Object = null;
         var _loc5_:String = null;
         var _loc6_:Object = null;
         var _loc7_:StoreItemVO = null;
         var _loc2_:Object = param1;
         this.model.reset();
         for(_loc3_ in _loc2_)
         {
            _loc4_ = _loc2_[_loc3_];
            for(_loc5_ in _loc4_)
            {
               if(_loc5_.indexOf("nonce") != -1)
               {
                  break;
               }
               _loc6_ = _loc4_[_loc5_];
               _loc7_ = new StoreItemVO(_loc6_);
               if(_loc7_.purchasable)
               {
                  this.model.addItem(_loc7_);
               }
               if(_loc7_.itemID == LUCK_CHEST_ID)
               {
                  this.luckChestModel.addLuckChestPrize(_loc7_);
               }
               if(_loc7_.itemID == DAILY_DEAL_ID_A)
               {
                  if(!this.player.isFunder || Boolean(this.cookie.getValue("pendingFunder")))
                  {
                     this.luckChestModel.addDailyDealPrize(_loc7_);
                  }
               }
               if(_loc7_.itemID == DAILY_DEAL_ID_B)
               {
                  if(this.player.isFunder && !this.cookie.getValue("pendingFunder"))
                  {
                     this.luckChestModel.addDailyDealPrize(_loc7_);
                  }
               }
               if(_loc7_.itemID == DAILY_SALE_ID_A)
               {
                  if(this.player.isFunder && !this.cookie.getValue("pendingFunder"))
                  {
                     this.luckChestModel.addDailySalePrize(_loc7_);
                  }
               }
               if(_loc7_.itemID == DAILY_SALE_ID_B)
               {
                  if(!this.player.isFunder || Boolean(this.cookie.getValue("pendingFunder")))
                  {
                     this.luckChestModel.addDailySalePrize(_loc7_);
                  }
               }
            }
         }
      }
   }
}

